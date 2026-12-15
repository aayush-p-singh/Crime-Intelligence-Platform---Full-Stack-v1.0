"""Offline backups, isolated restoration and owner-local reproducible packages."""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

from recovery.assets import ROOT, BACKEND, BASELINE, verify_originals, write_json, sha256
from recovery.backup import native_dump, verify_archive, timestamp
from recovery.local_neo4j import stop, start, admin, prepare
from phase4.operations import restore_fresh
from phase5.graph import verify
from phase5.plan import build_plan


def post_native():
    config = ROOT / '.recovery-local/primary.local.json'
    graph = verify(config)
    stop('primary')
    try:
        result = native_dump(config, admin)
    finally:
        start('primary')
    verify_archive(ROOT / result['archive'], ROOT / result['manifest'])
    record = {'phase': 5, 'stage': 'post', 'graphSchemaVersion': 1, 'migrationVersion': 'ncrb-summary-pdf-v1', 'graph': graph, **result}
    write_json((ROOT / result['archive']).parent / 'phase5-manifest.json', record)
    write_json(ROOT / 'phase5/evidence/post-backup.json', record)
    return record


def restore_post():
    metadata = json.loads((ROOT / 'phase5/evidence/post-backup.json').read_text())
    restored = restore_fresh('phase5-restore', ROOT / metadata['archive'], ROOT / metadata['manifest'])
    result = verify(ROOT / '.recovery-local/phase5-restore.local.json')
    record = {**restored, 'verification': result, 'allManagedPropertiesEdgesAndLegacyStatesMatched': True}
    write_json(ROOT / 'phase5/evidence/native-restoration.json', record)
    stop('phase5-restore')
    return record


def logical():
    plan = build_plan()
    directory = ROOT / '.recovery-local/backups'
    stamp = timestamp()
    archive = directory / ('phase5-logical-' + stamp + '.zip')
    files = {'crime-intelligence-platform/' + name: BACKEND / name for name in BASELINE}
    for folder in ('recovery', 'phase4', 'phase5'):
        for p in (ROOT / folder).rglob('*'):
            if p.is_file() and p.suffix in {'.py','.json','.md','.ps1','.java','.in','.lock','.cypher','.example'} and not any(part in ('__pycache__','.pytest_cache','logs','evidence') for part in p.parts):
                files[p.relative_to(ROOT).as_posix()] = p
    # Include the reviewed application delta as code, never env/config storage.
    for folder in ('crime-intelligence-platform', 'crime-intelligence-ui/src', 'phase3'):
        for p in (ROOT / folder).rglob('*'):
            if p.is_file() and p.suffix in {'.py','.tsx','.ts','.ps1'} and not any(part in ('.venv','__pycache__','tests','evidence') for part in p.parts):
                files[p.relative_to(ROOT).as_posix()] = p
    acquisition = json.loads((ROOT / 'phase5/manifests/acquisition.json').read_text())
    for s in acquisition:
        if s['status'] == 'downloaded':
            p = ROOT / '.recovery-local/phase5/sources' / (s['sha256'] + '.' + s['format'])
            if sha256(p) != s['sha256']:
                raise ValueError('Source artifact changed')
            files[p.relative_to(ROOT).as_posix()] = p
    p = ROOT / '.recovery-local/phase5/normalized/official.json'
    files[p.relative_to(ROOT).as_posix()] = p
    manifest = {'formatVersion':1, 'phase':5, 'planSha256':plan['planSha256'],
                'codeBaselineCheckpoint':'58105f6bde4553e6103bf513751752f6a2d24a62',
                'originalAssets':verify_originals(), 'members':{name:sha256(path) for name,path in sorted(files.items())},
                'redistribution':'Owner-local recovery archive; source reproduction permission not inferred', 'containsCredentials':False}
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
        for name, path in sorted(files.items()):
            z.write(path, name)
        z.writestr('phase5-logical-manifest.json', json.dumps(manifest, indent=2) + '\n')
    destination = ROOT / ('.recovery-local/phase5/reconstruction-' + stamp)
    destination.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError('Archive CRC failure')
        for name in z.namelist():
            if not (destination / name).resolve().is_relative_to(destination.resolve()):
                raise ValueError('Unsafe archive member')
        z.extractall(destination)
    for name, digest in manifest['members'].items():
        if sha256(destination / name) != digest:
            raise ValueError('Member checksum mismatch')
    code = "import sys;sys.path.insert(0,sys.argv[1]);from phase5.plan import build_plan;print(build_plan()['planSha256'])"
    env = {k:v for k,v in os.environ.items() if not k.startswith(('CIP_','NEO4J_','SARVAM_','GNANI_','SUPABASE_','VITE_'))}
    result = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(destination)], cwd=destination, env=env, capture_output=True, text=True, check=True, timeout=90)
    if result.stdout.strip() != plan['planSha256']:
        raise ValueError('Standalone reconstructed plan differs')
    record = {'archive':archive.relative_to(ROOT).as_posix(), 'sha256':sha256(archive), 'bytes':archive.stat().st_size,
              'membersVerified':len(files)+1, 'planSha256':plan['planSha256'], 'standaloneSourceReconstructionMatched':True,
              'extractedRoot':destination.relative_to(ROOT).as_posix()}
    write_json(archive.with_suffix('.manifest.json'), {**record, 'contents':manifest})
    write_json(ROOT / 'phase5/evidence/logical-backup.json', record)
    return record


def logical_rehearsal():
    """Rebuild an empty isolated database without loading a native dump."""
    metadata = json.loads((ROOT / 'phase5/evidence/logical-backup.json').read_text())
    if sha256(ROOT / metadata['archive']) != metadata['sha256'] or not metadata['standaloneSourceReconstructionMatched']:
        raise ValueError('Unverified logical package')
    prepare('phase5-logical')
    start('phase5-logical')
    path = ROOT / '.recovery-local/phase5-logical.local.json'
    from recovery.graph import run_loader
    from phase4.graph import migrate
    from phase5.graph import ingest
    baseline = run_loader(ROOT / 'recovery/artifacts/historical-recovery.json', path, apply=True)
    temporal = migrate(path, apply=True)
    imported = ingest(path, apply=True, publish=True)
    repeated = ingest(path, apply=True, publish=True)
    graph = verify(path)
    if graph['planSha256'] != metadata['planSha256'] or not repeated['idempotent']:
        raise ValueError('Logical reconstruction mismatch')
    record = {'logicalArchiveSha256':metadata['sha256'], 'standalonePackagedSourcePlanMatched':True,
              'emptyDatabaseLegacyRebuild':baseline, 'phase4Rebuild':temporal, 'phase5Rebuild':imported,
              'repeat':repeated, 'verification':graph, 'nativeDumpUsed':False}
    write_json(ROOT / 'phase5/evidence/logical-reconstruction.json', record)
    stop('phase5-logical')
    return record
