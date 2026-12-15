"""Reviewed source collections; publishers/layouts/definitions are never inferred."""
import json
import re
from urllib.parse import urlsplit
from recovery.assets import ROOT, content_hash
from phase5.acquisition import trusted

DEFAULT = ROOT / 'phase6/registry.json'


def load(path=DEFAULT):
    registry = json.loads(path.read_text(encoding='utf-8'))
    if registry.get('publisher') != 'National Crime Records Bureau, Ministry of Home Affairs, Government of India':
        raise ValueError('Unapproved publisher; a new adapter/publisher needs review')
    if registry.get('version') != 1 or registry.get('adapter') != 'ncrb-summary-pdf-v1':
        raise ValueError('Unapproved registry version or adapter')
    if registry.get('coverage') != 36 or registry.get('classification') not in ('IPC/BNS-2024-transition','BNS-and-SLL'):
        raise ValueError('Unreviewed geography or statistical definitions')
    if set(s['id'] for s in registry['sources']) != {'national','ipc-bns','sll','total','women','cyber','methodology'}:
        raise ValueError('Incomplete required source collection')
    if len(registry['sources']) != 7:
        raise ValueError('Duplicate source identity')
    if set(registry.get('layoutSignatures',{}))!={s['id'] for s in registry['sources']} or any(not re.fullmatch('[a-f0-9]{64}',v) for v in registry['layoutSignatures'].values()):
        raise ValueError('Reviewed structural signatures required')
    if not re.fullmatch('[a-f0-9]{64}',registry.get('approvedMethodologySha256','')):
        raise ValueError('Explicit reviewed methodology checksum required')
    retention=registry.get('backupRetention',{})
    if retention.get('automaticPruning',False) or retention.get('newArchives','retain-all')!='retain-all':
        raise ValueError('Backup pruning requires a separately approved policy; CADE currently retains all archives')
    for source in registry['sources']:
        trusted(source['url'])
        if urlsplit(source['url']).hostname not in registry['allowedHosts'] or source['format'] != 'pdf':
            raise ValueError('Unapproved source host/format')
        years = source['reportingYears']
        if len(years)!=3 or any(type(y) is not int or not 2022<=y<=2200 for y in years) or years != list(range(years[0],years[0]+3)) or not source.get('table'):
            raise ValueError('Unknown reference period/table adapter; review required')
        if years != registry['sources'][0]['reportingYears'] or source['publisher'] != registry['publisher']:
            raise ValueError('Mixed collection periods or publishers')
    trusted(registry['catalog'])
    for key in ('discoverySeconds','revisionSeconds'):
        if type(registry[key]) is not int or registry[key] < 60:
            raise ValueError('Polling interval too aggressive')
    return registry


def fingerprint(registry):
    return content_hash(registry)
