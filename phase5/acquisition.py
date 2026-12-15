"""Bounded government-only HTTPS acquisition; immutable content-addressed storage."""
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urljoin

import requests

from recovery.assets import ROOT, write_json

STORE = ROOT / '.recovery-local/phase5/sources'
HOSTS = {'ncrb.gov.in', 'www.ncrb.gov.in', 'www.ncrb.mha.gov.in', 'data.gov.in',
         'www.data.gov.in', 'api.data.gov.in', 'www.mha.gov.in', 'www.pib.gov.in',
         'sansad.in', 'www.indiacode.nic.in'}
MAX_BYTES = 30 * 1024 * 1024


def trusted(url):
    p = urlsplit(url)
    if p.scheme != 'https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None, 443) or p.fragment:
        raise ValueError('Untrusted or credential-bearing source URL')
    return url


def signature(data, kind):
    if not data or len(data) > MAX_BYTES:
        raise ValueError('Empty/oversized artifact')
    if kind == 'pdf' and not data.startswith(b'%PDF-'):
        raise ValueError('Invalid PDF signature')
    if kind == 'xlsx' and not data.startswith(b'PK\x03\x04'):
        raise ValueError('Invalid workbook signature')
    if kind == 'csv' and (b'\0' in data or data.lstrip().lower().startswith((b'<html', b'<!doctype'))):
        raise ValueError('Invalid CSV content')
    if kind not in ('pdf', 'xlsx', 'csv', 'html'):
        raise ValueError('Unsupported format')


def acquire(source, *, session=None, store=STORE, conditional=None):
    """A source must contain a separately reviewed exact URL and descriptive metadata."""
    session = session or requests.Session()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', str(source.get('id', 'source'))):
        raise ValueError('Invalid source identity')
    url = trusted(source['url'])
    stamp = datetime.now(timezone.utc).isoformat()
    redirects = []
    for hop in range(4):
        response = None
        for attempt in range(2):
            try:
                headers = {}
                if conditional:
                    if conditional.get('etag'): headers['If-None-Match'] = conditional['etag']
                    if conditional.get('lastModified'): headers['If-Modified-Since'] = conditional['lastModified']
                options = {'headers':headers} if headers else {}
                response = session.get(url, timeout=(10, 40), stream=True, allow_redirects=False, **options)
                if response.status_code not in (502, 503, 504) or attempt == 1:
                    break
                response.close()
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 1:
                    raise
            time.sleep(1)
        if response.status_code in (301, 302, 303, 307, 308):
            next_url = trusted(urljoin(url, response.headers['Location']))
            redirects.append({'from': url, 'to': next_url})
            response.close()
            url = next_url
            continue
        if response.status_code == 304:
            response.close()
            if not conditional or conditional.get('url') != source['url']:
                raise ValueError('Unbound conditional response')
            path = Path(store) / (conditional['sha256'] + '.' + source['format'])
            if hashlib.sha256(path.read_bytes()).hexdigest() != conditional['sha256']:
                raise ValueError('Conditional cache artifact changed')
            return {**conditional, 'checkedAt':stamp, 'unchangedHTTP':True}
        response.raise_for_status()
        if int(response.headers.get('Content-Length', 0)) > MAX_BYTES:
            response.close()
            raise ValueError('Artifact exceeds byte limit')
        data = bytearray()
        try:
            for chunk in response.iter_content(65536):
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    raise ValueError('Streaming artifact exceeds byte limit')
        finally:
            response.close()
        signature(data, source['format'])
        content_type = response.headers.get('Content-Type', '').lower()
        if source['format'] == 'pdf' and 'pdf' not in content_type and 'octet-stream' not in content_type:
            raise ValueError('Unexpected PDF content type')
        digest = hashlib.sha256(data).hexdigest()
        store = Path(store)
        store.mkdir(parents=True, exist_ok=True)
        target = store / (digest + '.' + source['format'])
        duplicate = target.exists()
        if duplicate:
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError('Stored artifact was modified')
        else:
            with target.open('xb') as stream:
                stream.write(data)
        record = {**source, 'finalUrl': url, 'retrievedAt': stamp, 'sha256': digest,
                'bytes': len(data), 'contentType': content_type, 'redirects': redirects,
                'artifact': 'sha256:' + digest, 'duplicate': duplicate,
                'storagePolicy': 'owner-local; redistribution permission not established',
                'etag':response.headers.get('ETag'), 'lastModified':response.headers.get('Last-Modified')}
        # Re-checking identical bytes must not change the immutable SourceRelease
        # or manufacture a statistical revision from a new retrieval timestamp.
        metadata = store / (digest + '.' + str(source.get('id', 'source')) + '.metadata.json')
        if metadata.exists():
            first = json.loads(metadata.read_text(encoding='utf-8'))
            if first['sha256'] != digest or first['url'] != source['url']:
                raise ValueError('Immutable source metadata conflict')
            record['retrievedAt'] = first['retrievedAt']
        else:
            with metadata.open('x', encoding='utf-8') as stream:
                json.dump(record, stream, indent=2)
        record['checkedAt'] = stamp
        return record
    raise ValueError('Too many redirects')


def acquire_registered():
    sources = json.loads((ROOT / 'phase5/manifests/sources.json').read_text(encoding='utf-8'))
    results = []
    for source in sources:
        try:
            results.append({'status': 'downloaded', **acquire(source)})
        except (requests.RequestException, ValueError) as error:
            results.append({**source, 'status': 'inaccessible', 'errorType': type(error).__name__})
        time.sleep(1)
    # Preserve every prior acquisition manifest as well as every artifact version.
    current = ROOT / 'phase5/manifests/acquisition.json'
    if current.exists():
        previous = current.read_bytes()
        versions = ROOT / '.recovery-local/phase5/manifest-versions'
        versions.mkdir(exist_ok=True)
        version = versions / (hashlib.sha256(previous).hexdigest() + '.json')
        if not version.exists():
            with version.open('xb') as stream:
                stream.write(previous)
    write_json(current, results)
    return results


if __name__ == '__main__':
    print(json.dumps(acquire_registered(), indent=2))
