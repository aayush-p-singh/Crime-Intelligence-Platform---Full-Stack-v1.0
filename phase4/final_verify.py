"""Read-only preservation, numerical reconciliation and primary graph verification at handoff."""
import json
import sys
from recovery.assets import ROOT,ARTIFACTS,verify_originals,sha256,write_json
from recovery.backup import verify_archive
from recovery.graph import read_config,connect,verify_identity
from phase4.graph import verify


def main():
    evidence=ROOT/'phase4/evidence'
    assets=verify_originals()
    originals=json.loads((ARTIFACTS/'backup-results.json').read_text(encoding='utf-8'))
    backup_hashes={}
    for kind in ('native','logical'):
        entry=originals[kind];actual=sha256(ROOT/entry['archive'])
        if actual!=entry['sha256']:raise ValueError('Original Phase 2 archive changed')
        backup_hashes[kind]=actual
    fresh={}
    for stage in ('pre','post'):
        record=json.loads((evidence/f'{stage}-migration-backup.json').read_text(encoding='utf-8'))
        verified=verify_archive(ROOT/record['archive'],ROOT/record['manifest'])
        fresh[stage]={'sha256':verified['sha256'],'bytes':verified['bytes'],'schemaVersion':record['graphSchemaVersion']}
    graph=verify(ROOT/'.recovery-local/primary.local.json')
    config=read_config(ROOT/'.recovery-local/primary.local.json')
    with connect(config) as driver,driver.session(database='neo4j') as session:
        verify_identity(session,config)
        total_nodes=session.run('MATCH (n) RETURN count(n) AS n').single()['n']
        total_edges=session.run('MATCH ()-[r]->() RETURN count(r) AS n').single()['n']
        no_new_years=session.run('MATCH (o:CrimeObservation) WHERE o.referenceYear>$year RETURN count(o) AS n',year=2022).single()['n']==0
        no_fixtures=session.run('MATCH (n:TemporalEntity) WHERE n.sourceAuthority=$classification OR any(flag IN coalesce(n.qualityFlags,[]) WHERE flag=$flag) RETURN count(n) AS n',classification='synthetic-test-only',flag='SYNTHETIC_TEST_ONLY').single()['n']==0
        if (total_nodes,total_edges)!=(474,1297) or not no_new_years or not no_fixtures:raise ValueError('Primary graph contains unexpected data')
    sys.path.insert(0,str(ROOT/'crime-intelligence-platform'))
    from application_config import ApplicationConfig
    from app import create_app
    app=create_app(ApplicationConfig(reader_mode='temporal',recovery_config_path=str(ROOT/'.recovery-local/primary.local.json')))
    client=app.test_client()
    assert client.get('/health/ready').status_code==200
    metrics=client.get('/api/dashboard/kpis').json
    assert [r['value'] for r in metrics['history']]==[6601285,6096310,5824946]
    assert metrics['combinedHistoricalCrime']==18522541 and metrics['totalWomenCrime']==445256
    assert client.get('/api/state/telangana').json['population2011'] is None
    assert client.get('/api/state/ladakh').json['population2011'] is None
    predictions={name:client.get('/api/predict/'+name).json for name in ('andhra pradesh','delhi','nagaland')}
    assert [predictions[n]['risk'] for n in predictions]==['High','High','Low']
    app.extensions['database'].close()
    result={'protectedAssetSha256':assets,'originalPhase2ArchiveSha256':backup_hashes,'freshNativeBackups':fresh,'graph':graph,'totalNodes':total_nodes,'totalRelationships':total_edges,'primaryContainsNoPost2022CrimeObservations':no_new_years,'primaryContainsNoSyntheticFixtures':no_fixtures,'historicalMetrics':metrics,'experimentalModelSamples':predictions,'primaryReadyStatus':200}
    write_json(evidence/'final-preservation-reconciliation.json',result)
    print('Final primary verification: 474 nodes, 1297 relationships; original assets/backups unchanged; no synthetic or post-2022 crime observations')


if __name__=='__main__':main()
