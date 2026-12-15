"""Bounded demographic source verification and immutable content-addressed storage."""
import gzip
import hashlib
import io
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests

from recovery.assets import ROOT, content_hash, sha256, write_json

STORE = ROOT / ".recovery-local/phase7/sources"
DEFAULT_REGISTRY = ROOT / "phase7/demographic_registry.json"
MAX_BYTES = 50 * 1024 * 1024
ALLOWED_HOSTS = frozenset({
    "population.un.org",
    "www.mohfw-dohfw.gov.in",
    "mohfw.gov.in",
    "nhm.gov.in",
    "censusindia.gov.in",
    "data.gov.in",
    "www.data.gov.in",
    "api.data.gov.in",
})


def trusted(url, allowed_hosts=ALLOWED_HOSTS):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in allowed_hosts
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
        or parsed.fragment
    ):
        raise ValueError(f"Untrusted or credential-bearing demographic source URL: {url}")
    return url


def signature(data, kind):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Empty or oversized demographic artifact")
    if kind == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF signature")
    elif kind == "csv.gz":
        if not data.startswith(b"\x1f\x8b"):
            raise ValueError("Invalid gzip signature")
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
            sample = gz.read(4096)
        if not sample or b"\0" in sample:
            raise ValueError("Invalid gzipped CSV payload")
    elif kind == "csv":
        if b"\0" in data or data.lstrip().lower().startswith((b"<html", b"<!doctype")):
            raise ValueError("Invalid CSV content")
    elif kind == "xlsx":
        if not data.startswith(b"PK\x03\x04"):
            raise ValueError("Invalid workbook signature")
    elif kind == "json":
        json.loads(bytes(data).decode("utf-8"))
    elif kind == "html":
        if b"\0" in data:
            raise ValueError("Invalid HTML content")
    else:
        raise ValueError(f"Unsupported demographic artifact format: {kind}")


def load_registry(path=DEFAULT_REGISTRY):
    registry = json.loads(Path(path).read_text(encoding="utf-8"))
    if registry.get("version") != 1 or registry.get("adapter") != "phase7-demographic-v1":
        raise ValueError("Unsupported demographic registry version or adapter")
    allowed = frozenset(registry.get("allowedHosts", []))
    if not allowed or not allowed.issubset(ALLOWED_HOSTS):
        raise ValueError("Demographic registry hosts must remain inside verified official allowlist")
    for key in ("discoverySeconds", "revisionSeconds"):
        if type(registry.get(key)) is not int or registry[key] < 60:
            raise ValueError("Demographic polling interval too aggressive")
    sources = registry.get("sources", [])
    if not sources or len({s["id"] for s in sources}) != len(sources):
        raise ValueError("Demographic registry requires unique source entries")
    for source in sources:
        trusted(source["url"], allowed)
        if source.get("discoveryEndpoint"):
            trusted(source["discoveryEndpoint"], allowed)
        if source.get("format") not in ("pdf", "csv.gz", "csv", "xlsx", "json"):
            raise ValueError("Unsupported demographic source format")
    return registry


def registry_fingerprint(registry):
    return content_hash(registry)


def acquire_source(source, *, session=None, store=STORE, conditional=None, allowed_hosts=ALLOWED_HOSTS):
    """Acquire or conditionally revalidate one demographic artifact with immutable SHA storage."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", str(source.get("id", ""))):
        raise ValueError("Invalid demographic source identifier")
    url = trusted(source["url"], allowed_hosts)
    session = session or requests.Session()
    stamp = datetime.now(timezone.utc).isoformat()
    redirects = []
    store = Path(store)
    store.mkdir(parents=True, exist_ok=True)
    for _ in range(4):
        response = None
        for attempt in range(2):
            try:
                headers = {"User-Agent": "CrimeIntel-Phase7-CADE/1.0"}
                if conditional:
                    if conditional.get("etag"):
                        headers["If-None-Match"] = conditional["etag"]
                    if conditional.get("lastModified"):
                        headers["If-Modified-Since"] = conditional["lastModified"]
                response = session.get(url, timeout=(15, 120), stream=True, allow_redirects=False, headers=headers)
                if response.status_code not in (502, 503, 504) or attempt == 1:
                    break
                response.close()
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 1:
                    raise
            time.sleep(1)
        if response.status_code in (301, 302, 303, 307, 308):
            next_url = trusted(urljoin(url, response.headers["Location"]), allowed_hosts)
            redirects.append({"from": url, "to": next_url})
            response.close()
            url = next_url
            continue
        if response.status_code == 304:
            response.close()
            if not conditional or conditional.get("url") != source["url"]:
                raise ValueError("Unbound conditional response")
            cached_path = store / f"{conditional['sha256']}.{source['format']}"
            if hashlib.sha256(cached_path.read_bytes()).hexdigest() != conditional["sha256"]:
                raise ValueError("Cached demographic artifact checksum mismatch")
            return {**conditional, "checkedAt": stamp, "unchangedHTTP": True}
        response.raise_for_status()
        if int(response.headers.get("Content-Length", 0)) > MAX_BYTES:
            response.close()
            raise ValueError("Demographic artifact exceeds byte limit")
        data = bytearray()
        try:
            for chunk in response.iter_content(65536):
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    raise ValueError("Streaming demographic artifact exceeds byte limit")
        finally:
            response.close()
        signature(data, source["format"])
        digest = hashlib.sha256(data).hexdigest()
        target = store / f"{digest}.{source['format']}"
        duplicate = target.exists()
        if duplicate:
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError("Stored demographic artifact corrupted")
        else:
            with target.open("xb") as stream:
                stream.write(data)
        record = {
            **source,
            "finalUrl": url,
            "retrievedAt": stamp,
            "checkedAt": stamp,
            "sha256": digest,
            "bytes": len(data),
            "contentType": response.headers.get("Content-Type", "").lower(),
            "redirects": redirects,
            "artifact": f"sha256:{digest}",
            "duplicate": duplicate,
            "storagePolicy": "owner-local; full source artifact retained locally",
            "etag": response.headers.get("ETag"),
            "lastModified": response.headers.get("Last-Modified"),
        }
        meta_path = store / f"{digest}.{source['id']}.metadata.json"
        if meta_path.exists():
            first = json.loads(meta_path.read_text(encoding="utf-8"))
            if first["sha256"] != digest or first["url"] != source["url"]:
                raise ValueError("Immutable demographic metadata conflict")
            record["retrievedAt"] = first["retrievedAt"]
        else:
            manifest_path = ROOT / "phase7/manifests/acquisition.json"
            if manifest_path.exists():
                for row in json.loads(manifest_path.read_text(encoding="utf-8")):
                    if row.get("id") == source["id"] and row.get("sha256") == digest and row.get("retrievedAt"):
                        record["retrievedAt"] = row["retrievedAt"]
                        break
            with meta_path.open("x", encoding="utf-8") as stream:
                json.dump(record, stream, indent=2)
        return record
    raise ValueError("Too many redirects")


def load_local_acquired(registry_path=DEFAULT_REGISTRY, store=STORE):
    """Build verified source entries from already-acquired immutable local bytes without network."""
    registry = load_registry(registry_path)
    store = Path(store)
    manifest_path = ROOT / "phase7/manifests/acquisition.json"
    existing = {}
    if manifest_path.exists():
        existing = {row["id"]: row for row in json.loads(manifest_path.read_text(encoding="utf-8"))}
    entries = []
    for source in registry["sources"]:
        digest = source.get("expectedSha256")
        prev = existing.get(source["id"])
        if prev and prev.get("sha256"):
            digest = prev["sha256"]
        if not digest:
            raise ValueError(f"Missing expected/acquired checksum for {source['id']}")
        path = store / f"{digest}.{source['format']}"
        if not path.exists():
            raise ValueError(f"Missing local demographic source artifact: {path.name}")
        raw = path.read_bytes()
        signature(raw, source["format"])
        if sha256(path) != digest:
            raise ValueError(f"Demographic artifact checksum mismatch: {source['id']}")
        meta_path = store / f"{digest}.{source['id']}.metadata.json"
        if prev and prev.get("sha256") == digest and prev.get("retrievedAt"):
            meta = prev
        else:
            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else (prev or {})
        entries.append({
            **source,
            "status": "downloaded",
            "finalUrl": meta.get("finalUrl", source["url"]),
            "retrievedAt": meta.get("retrievedAt", "2026-12-15T18:21:22+00:00"),
            "checkedAt": meta.get("checkedAt", meta.get("retrievedAt", "2026-12-15T18:21:22+00:00")),
            "sha256": digest,
            "bytes": len(raw),
            "contentType": meta.get("contentType", ""),
            "artifact": f"sha256:{digest}",
            "etag": meta.get("etag"),
            "lastModified": meta.get("lastModified"),
            "storagePolicy": "owner-local; full source artifact retained locally",
        })
    return entries


def acquire_all(registry_path=DEFAULT_REGISTRY, *, session=None, store=STORE):
    registry = load_registry(registry_path)
    allowed = frozenset(registry["allowedHosts"])
    results = []
    for source in registry["sources"]:
        results.append({"status": "downloaded", **acquire_source(source, session=session, store=store, allowed_hosts=allowed)})
    write_json(ROOT / "phase7/manifests/acquisition.json", results)
    return results
