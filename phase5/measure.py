"""Machine-specific bounded benchmarks; no production-scale inference."""
import statistics
import sys
import time
from recovery.assets import ROOT, write_json
from recovery.graph import read_config, connect


def main():
    sys.path.insert(0, str(ROOT / 'crime-intelligence-platform'))
    from application_config import ApplicationConfig
    from graph.neo4j_connection import Neo4jConnection
    from services.analytics import AnalyticsService
    from phase4.queries import CRIME
    from phase4.schema import OWNER
    config = ApplicationConfig(reader_mode='temporal', recovery_config_path=str(ROOT / '.recovery-local/primary.local.json'))
    db = Neo4jConnection(config)
    analytics = AnalyticsService(db)
    result = {}
    for name, fn in {'national':analytics.national, 'jurisdiction':lambda:analytics.state('delhi'), 'comparison':lambda:analytics.comparison('delhi','bihar'), 'graph':lambda:analytics.graph('delhi')}.items():
        fn()
        samples = []
        for _ in range(5):
            start = time.perf_counter()
            fn()
            samples.append((time.perf_counter() - start) * 1000)
        result[name] = {'medianMs':statistics.median(samples), 'samplesMs':samples}
    result['databaseBytes'] = sum(p.stat().st_size for p in (ROOT / '.recovery-local/neo4j/primary/data').rglob('*') if p.is_file())
    c = read_config(ROOT / '.recovery-local/primary.local.json')
    with connect(c) as driver, driver.session(database='neo4j') as session:
        rev = session.run('MATCH (s:GraphSchema {id:$id}) RETURN s.activeRevisionId AS r', id='ci:official-data-schema').single()['r']
        def tree(plan):
            return {'operator':plan['operatorType'], 'children':[tree(c) for c in plan.get('children',[])]}
        result['periodQueryPlan'] = tree(session.run('EXPLAIN MATCH (o:CrimeObservation {jurisdictionId:$jid,referenceYear:$year,revisionId:$revision}) RETURN o.value', jid='ci:j:0001', year=2024, revision=rev).consume().plan)
        result['actualSelectedYearQueryPlan'] = tree(session.run('EXPLAIN ' + CRIME, owner=OWNER, revisionId=rev, jurisdictionId=None, year=2024, category='ci:category:official-total-ipc-bns-2024', metric='registered_cases', limit=2000).consume().plan)
        result['observationCoverage'] = [dict(r) for r in session.run('MATCH (o:CrimeObservation {revisionId:$revision}) RETURN o.referenceYear AS year,o.categoryId AS category,o.metricType AS metric,count(o) AS observations ORDER BY year,category,metric', revision=rev)]
    result.update(machineSpecific=True, sampleSize=5, optimization='Reuse validated observation/category reads within one short-lived analytical operation only; no cross-request cache or stale accepted values', scope='Small local dataset, concurrent validation may affect timings; not production-scale evidence')
    write_json(ROOT / 'phase5/evidence/performance-after.json', result)
    db.close()
    print({k:round(v['medianMs'],2) for k,v in result.items() if isinstance(v,dict) and 'medianMs' in v})


if __name__ == '__main__':
    main()
