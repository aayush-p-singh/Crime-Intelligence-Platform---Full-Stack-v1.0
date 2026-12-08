"""Phase 3 checkpoint evidence, public contracts and machine-specific baseline timings."""
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path
from recovery.assets import ROOT, ARTIFACTS, sha256, verify_originals, write_json
from recovery.graph import verify_database


def stable(value):
    if isinstance(value, dict):
        return {k: stable(v) for k,v in value.items() if k not in {"generatedAt", "retrievalTimestamp", "lastUpdated", "requestId"}}
    if isinstance(value, list): return [stable(v) for v in value]
    return value


def main():
    evidence=ROOT/"phase4/evidence"
    assets=verify_originals()
    primary=verify_database(ARTIFACTS/"historical-recovery.json",ROOT/".recovery-local/primary.local.json")
    old=json.loads((ARTIFACTS/"backup-results.json").read_text())
    for kind in ("native","logical"): assert sha256(ROOT/old[kind]["archive"])==old[kind]["sha256"]
    sys.path.insert(0,str(ROOT/"crime-intelligence-platform"))
    from application_config import ApplicationConfig
    from app import create_app
    app=create_app(ApplicationConfig(recovery_config_path=str(ROOT/".recovery-local/primary.local.json")))
    client=app.test_client()
    paths=["/states","/api/dashboard/kpis","/map-data","/api/state/delhi","/compare/delhi/bihar","/api/graph/delhi","/api/report","/api/report?states=delhi","/api/report?states=delhi%7Cbihar","/api/predict/nagaland","/api/executive-briefing"]
    responses={}
    for path in paths:
        r=client.get(path);assert r.status_code==200
        responses[path]=stable(r.json)
    write_json(evidence/"phase3-api-fixtures.json",responses)
    analytics=app.extensions["analytics"]
    timings={}
    for name, operation in {"national":analytics.national,"jurisdiction":lambda:analytics.state('delhi'),"comparison":lambda:analytics.comparison('delhi','bihar'),"graph":lambda:analytics.graph('delhi')}.items():
        operation();samples=[]
        for _ in range(10):
            start=time.perf_counter();operation();samples.append((time.perf_counter()-start)*1000)
        timings[name]={"samplesMs":samples,"medianMs":statistics.median(samples)}
    write_json(evidence/"performance-before.json",{"machineSpecific":True,"sampleSize":10,"operations":timings,"lineage":None,"lineageReason":"No temporal lineage graph exists before migration","databaseBytes":sum(p.stat().st_size for p in (ROOT/'.recovery-local/neo4j/primary/data').rglob('*') if p.is_file())})
    expected=json.loads((ROOT/'phase3/evidence/files.json').read_text())
    git=lambda *args:subprocess.check_output(['git',*args],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).splitlines()
    actual=set(git('diff','--name-only','HEAD')+git('ls-files','--others','--exclude-standard'))
    phase3=set(expected['created']+expected['modified'])
    unrelated=sorted(actual-phase3-{p for p in actual if p.startswith('phase4/')})
    if unrelated: raise ValueError('Unexpected owner changes: '+', '.join(unrelated))
    write_json(evidence/"checkpoint-preflight.json",{"head":git('rev-parse','HEAD')[0],"branch":git('branch','--show-current')[0],"protectedAssets":assets,"primary":primary,"phase2BackupChecksums":{k:old[k]['sha256'] for k in ('native','logical')},"phase3Files":sorted(phase3),"unrelatedChanges":unrelated})
    app.extensions['database'].close()
    print('Phase 3 contracts recorded; protected assets/backups/database verified; no unrelated changes')


if __name__=='__main__':main()
