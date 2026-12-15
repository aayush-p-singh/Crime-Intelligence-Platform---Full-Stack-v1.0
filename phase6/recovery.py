"""Owner-local, hashed logical packages with reproducible source and full snapshot plans."""
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from recovery.assets import ROOT, sha256, write_json
from recovery.backup import timestamp
from phase6.revisions import load_plan, save_plan


def package(state, plan):
    plan_path=save_plan(state.home,plan)
    previous=json.loads((ROOT/'phase5/evidence/logical-backup.json').read_text())
    old=ROOT/previous['archive']
    if sha256(old)!=previous['sha256']:raise ValueError('Original recovery package changed')
    archive=ROOT/'.recovery-local/backups'/('cade-logical-'+timestamp()+'.zip')
    payload={}
    with zipfile.ZipFile(old) as z:
        for name in z.namelist():
            if name!='phase5-logical-manifest.json':payload[name]=z.read(name)
    # Refresh project-owned code, including the CADE delta. Never include env/runtime state.
    for folder in ('recovery','phase3','phase4','phase5','phase6','phase7','crime-intelligence-platform','crime-intelligence-ui/src'):
        if not (ROOT/folder).exists():continue
        for p in (ROOT/folder).rglob('*'):
            if p.is_file() and p.suffix in ('.py','.ps1','.java','.json','.md','.in','.lock','.cypher','.tsx','.ts','.cjs') and not any(s in ('.venv','__pycache__','node_modules','evidence','logs') for s in p.parts):
                payload[p.relative_to(ROOT).as_posix()]=p.read_bytes()
    for p in (state.home/'sources').glob('*'):
        if p.is_file():payload['.recovery-local/phase6/sources/'+p.name]=p.read_bytes()
    for p in (state.home/'plans').glob('*.json'):
        payload['.recovery-local/phase6/plans/'+p.name]=p.read_bytes()
    payload['cade-journal.json']=(json.dumps({'candidates':state.rows('candidates'),'sources':state.rows('sources'),'recentRuns':state.history(100)},indent=2)+'\n').encode('utf-8')
    import hashlib
    manifest={'formatVersion':1,'planSha256':plan['planSha256'],'acceptedRevisionId':plan['modernRevisionId'],
        'planMember':'.recovery-local/phase6/plans/'+plan_path.name,'members':{k:hashlib.sha256(v).hexdigest() for k,v in payload.items()},
        'redistribution':'Owner-local only; government source permissions unresolved','containsCredentials':False}
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in payload.items():z.writestr(name,data)
        z.writestr('cade-manifest.json',json.dumps(manifest,indent=2)+'\n')
    record={'archive':archive.relative_to(ROOT).as_posix(),'sha256':sha256(archive),'bytes':archive.stat().st_size,'planSha256':plan['planSha256'],'memberCount':len(payload)+1}
    write_json(archive.with_suffix('.manifest.json'),{**record,'contents':manifest})
    verify_package(archive,record['sha256'])
    return record


def verify_package(archive, expected):
    import hashlib
    if sha256(Path(archive))!=expected:raise ValueError('Recovery package checksum mismatch')
    with zipfile.ZipFile(archive) as z:
        manifest=json.loads(z.read('cade-manifest.json'))
        if z.testzip() is not None:raise ValueError('Recovery package CRC failure')
        for name,digest in manifest['members'].items():
            if hashlib.sha256(z.read(name)).hexdigest()!=digest:raise ValueError('Logical member changed')
        plan=json.loads(z.read(manifest['planMember']))
        from phase4.plan import validate_plan
        validate_plan(plan)
        if plan['planSha256']!=manifest['planSha256']:raise ValueError('Recovery plan mismatch')
        return manifest


def reconstruct(archive, expected, config_path, *, home):
    """Use only an EMPTY dedicated isolated database, without a native dump."""
    from phase6.graph import bootstrap,target
    from recovery.graph import run_loader
    manifest=verify_package(archive,expected)
    if target(config_path)['role'] not in ('cade-logical', 'phase7-logical'):raise ValueError('Dedicated empty logical role required')
    destination=Path(home)/('reconstructed-'+timestamp());destination.mkdir()
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not (destination/name).resolve().is_relative_to(destination.resolve()):raise ValueError('Unsafe archive path')
        z.extractall(destination)
    # Run the extracted implementation in isolated Python mode, not an import of live code.
    code='import sys;sys.path.insert(0,sys.argv[1]);from phase6.revisions import load_plan;print(load_plan(sys.argv[2])["planSha256"])'
    result=subprocess.run([sys.executable,'-I','-B','-c',code,str(destination),str(destination/manifest['planMember'])],capture_output=True,text=True,check=True,timeout=90)
    if result.stdout.strip()!=manifest['planSha256']:raise ValueError('Standalone reconstruction plan mismatch')
    run_loader(ROOT/'recovery/artifacts/historical-recovery.json',config_path,apply=True)
    plan=load_plan(destination/manifest['planMember'],manifest['planSha256'])
    graph=bootstrap(config_path,plan,home=home)
    return {'nativeDumpUsed':False,'standalonePackagedCodeVerified':True,'membersVerified':len(manifest['members']),'graph':graph}
