"""Machine-specific repeated legacy/temporal timings, exact graph size and actual EXPLAIN plans."""
import statistics
import sys
import time
from recovery.assets import ROOT,write_json
from phase4.graph import verify
from phase4.reader import TemporalReader


def main():
    sys.path.insert(0,str(ROOT/'crime-intelligence-platform'))
    from application_config import ApplicationConfig
    from app import create_app
    reports={}
    for mode in ('legacy','temporal'):
        app=create_app(ApplicationConfig(reader_mode=mode,recovery_config_path=str(ROOT/'.recovery-local/primary.local.json')))
        analytics=app.extensions['analytics'];reader=TemporalReader(app.extensions['database'])
        o=reader.observations('delhi',year=2022,metric='registered_cases',category='ci:category:ipc-sll-total')[0]
        operations={'national':analytics.national,'jurisdiction':lambda:analytics.state('delhi'),'comparison':lambda:analytics.comparison('delhi','bihar'),'lineage':lambda:reader.lineage(o['id']),'graph':lambda:analytics.graph('delhi')}
        timings={}
        for name,operation in operations.items():
            operation();samples=[]
            for _ in range(10):
                start=time.perf_counter();operation();samples.append((time.perf_counter()-start)*1000)
            timings[name]={'samplesMs':samples,'medianMs':statistics.median(samples)}
        reports[mode]=timings
        if mode=='temporal':
            db=app.extensions['database']
            with db.driver.session(database='neo4j',default_access_mode='READ') as session:
                result=session.run('EXPLAIN MATCH (o:CrimeObservation {jurisdictionId:$id,referenceYear:$year,revisionId:$revision}) RETURN o.value',id=reader.jurisdiction('delhi')['id'],year=2022,revision=reader.active()['revision']['id'])
                plan=result.consume().plan
                def operators(p):return {'operatorType':p['operatorType'],'identifiers':p.get('identifiers',[]),'children':[operators(c) for c in p.get('children',[])]}
                explain=operators(plan)
        app.extensions['database'].close()
    result={'machineSpecific':True,'smallLocalDatasetOnly':True,'samplesPerOperation':10,'timingsMs':reports,'databaseBytes':sum(p.stat().st_size for p in (ROOT/'.recovery-local/neo4j/primary/data').rglob('*') if p.is_file()),'graph':verify(ROOT/'.recovery-local/primary.local.json'),'actualExplainPlan':explain,'limitations':'Not a production-scale benchmark. Legacy graph timing includes strict validation before presenting a legacy projection of a migrated database.'}
    write_json(ROOT/'phase4/evidence/performance-after.json',result)
    print({mode:{name:round(t['medianMs'],2) for name,t in timings.items()} for mode,timings in reports.items()})


if __name__=='__main__':main()
