"""Versioned logical package, safe extraction and protected-source reconstruction proof."""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from recovery.assets import ROOT,BACKEND,BASELINE,sha256,verify_originals,write_json
from recovery.backup import timestamp
from phase4.plan import build_plan


def create_and_verify():
    verify_originals();plan=build_plan();stamp=timestamp()
    directory=ROOT/'.recovery-local/backups';directory.mkdir(exist_ok=True)
    archive=directory/f'phase4-logical-{stamp}.zip'
    files={f'crime-intelligence-platform/{name}':BACKEND/name for name in BASELINE}
    # These reviewed integration files apply the Phase 4 app delta to the Phase 3 checkpoint.
    for name in ('crime-intelligence-platform/app.py','crime-intelligence-platform/application_config.py',
                 'crime-intelligence-platform/graph/neo4j_connection.py','crime-intelligence-platform/services/analytics.py',
                 'crime-intelligence-platform/services/crime_officer.py','crime-intelligence-ui/src/routes/knowledge-graph.tsx','phase3/start.ps1'):
        files[name]=ROOT/name
    for folder in ('recovery','phase4'):
        for p in (ROOT/folder).rglob('*'):
            if p.is_file() and p.suffix in {'.py','.json','.md','.ps1','.java','.in','.lock','.cypher','.example','.txt'} and not any(k in p.parts for k in ('__pycache__','.pytest_cache','logs','evidence')) and '.local.' not in p.name:
                files[p.relative_to(ROOT).as_posix()]=p
    checkpoint=json.loads((ROOT/'phase4/evidence/checkpoint-preflight.json').read_text(encoding='utf-8'))['phase3Checkpoint']
    manifest={'formatVersion':1,'phase':4,'schemaVersion':1,'migrationVersion':plan['migrationVersion'],'planSha256':plan['planSha256'],'applicationBaselineCheckpoint':checkpoint,'originalAssets':verify_originals(),'members':{name:sha256(path) for name,path in sorted(files.items())},'containsCredentials':False}
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as output:
        for name,path in sorted(files.items()):output.write(path,name)
        output.writestr('phase4-logical-manifest.json',json.dumps(manifest,indent=2)+'\n')
    destination=ROOT/f'.recovery-local/phase4-logical-rehearsal-{stamp}'
    destination.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive) as source:
        if source.testzip() is not None:raise ValueError('Logical package CRC failure')
        for name in source.namelist():
            if not (destination/name).resolve().is_relative_to(destination.resolve()):raise ValueError('Unsafe archive member path')
        source.extractall(destination)
    for name,checksum in manifest['members'].items():
        if sha256(destination/name)!=checksum:raise ValueError('Logical member checksum failure')
    # Import the packaged code against the packaged original inputs, not this checkout.
    code='import sys,json;sys.path.insert(0,sys.argv[1]);from phase4.plan import build_plan;print(json.dumps({"planSha256":build_plan()["planSha256"]}))'
    env={k:v for k,v in os.environ.items() if not k.startswith(('CIP_','NEO4J_','SARVAM_','GNANI_','SUPABASE_','VITE_'))}
    result=subprocess.run([sys.executable,'-I','-B','-c',code,str(destination)],cwd=destination,env=env,capture_output=True,text=True,timeout=60,check=True)
    rebuilt=json.loads(result.stdout)
    if rebuilt['planSha256']!=plan['planSha256']:raise ValueError('Packaged reconstruction differs from canonical graph')
    record={'archive':archive.relative_to(ROOT).as_posix(),'sha256':sha256(archive),'bytes':archive.stat().st_size,'membersVerified':len(files)+1,'planSha256':plan['planSha256'],'standaloneProtectedSourceReconstructionMatched':True,'schemaVersion':1,'migrationVersion':plan['migrationVersion'],'reconstructedPlan':str((destination/'phase4/artifacts/temporal-plan.json').relative_to(ROOT))}
    write_json(archive.with_suffix('.manifest.json'),{**record,'contents':manifest})
    write_json(ROOT/'phase4/evidence/logical-backup.json',record)
    return record


if __name__=='__main__':print(create_and_verify())
