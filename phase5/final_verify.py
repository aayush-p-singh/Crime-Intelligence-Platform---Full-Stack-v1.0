"""Read-only final preservation, publication, analytics and legacy rollback proof."""
import json
import sys
from recovery.assets import ROOT, verify_originals, sha256, write_json
from recovery.graph import read_config, connect, verify_identity
from recovery.backup import verify_archive
from phase5.graph import verify


def main():
    assets = verify_originals()
    originals = json.loads((ROOT / 'recovery/artifacts/backup-results.json').read_text())
    old_backups = {}
    for kind in ('native', 'logical'):
        actual = sha256(ROOT / originals[kind]['archive'])
        if actual != originals[kind]['sha256']:
            raise ValueError('Original backup changed')
        old_backups[kind] = actual
    for kind in ('pre', 'post'):
        entry = json.loads((ROOT / f'phase5/evidence/{kind}-backup.json').read_text())
        verify_archive(ROOT / entry['archive'], ROOT / entry['manifest'])
    config_path = ROOT / '.recovery-local/primary.local.json'
    graph = verify(config_path)
    config = read_config(config_path)
    with connect(config) as driver, driver.session(database='neo4j') as session:
        verify_identity(session, config)
        actual_nodes = session.run('MATCH (n) RETURN count(n) AS n').single()['n']
        actual_edges = session.run('MATCH ()-[r]->() RETURN count(r) AS n').single()['n']
        synthetic = session.run('MATCH (n:TemporalEntity) WHERE n.sourceAuthority=$authority OR any(flag IN coalesce(n.qualityFlags,[]) WHERE flag=$flag) RETURN count(n) AS n', authority='synthetic-test-only', flag='SYNTHETIC_TEST_ONLY').single()['n']
        if (actual_nodes, actual_edges, synthetic) != (1863, 6564, 0):
            raise ValueError('Unexpected primary graph contents')
    sys.path.insert(0, str(ROOT / 'crime-intelligence-platform'))
    from application_config import ApplicationConfig
    from app import create_app
    app = create_app(ApplicationConfig(reader_mode='temporal', recovery_config_path=str(config_path)))
    client = app.test_client()
    metadata = client.get('/api/data/metadata').json
    if metadata['availableYears'] != [2020,2021,2022,2023,2024] or metadata['latestAcceptedYear'] != 2024:
        raise ValueError('Incorrect accepted periods')
    if '.recovery-local' in json.dumps(metadata) or 'password' in json.dumps(metadata).lower():
        raise ValueError('Private metadata leakage')
    annual = {}
    expected = {2020:6601285, 2021:6096310, 2022:5824946, 2023:6241569, 2024:5885867}
    for year, total in expected.items():
        response = client.get('/api/dashboard/kpis', query_string={'year':year})
        if response.status_code != 200 or response.json['totalCrime'] != total:
            raise ValueError('Annual national reconciliation failed')
        annual[str(year)] = response.json
    latest = annual['2024']
    assert latest['totalWomenCrime'] == 441534 and latest['totalCyberCrime'] == 101928
    assert annual['2022']['totalWomenCrime'] == 445256
    assert annual['2023']['derivedCrimeRate'] is None
    ready = client.get('/health/ready')
    assert ready.status_code == 200 and ready.json['historicalPeriod'] == '2024'
    assert client.get('/api/dashboard/kpis?year=2025').status_code == 404
    assert client.get('/api/predict/delhi?year=2024').status_code == 400
    assert client.post('/api/officer', json={'message':'latest crime'}).status_code == 401
    predictions = {name:client.get('/api/predict/' + name + '?year=2022').json for name in ('andhra pradesh','delhi','nagaland')}
    assert [p['risk'] for p in predictions.values()] == ['High','High','Low']
    state = client.get('/api/state/delhi?year=2024').json
    assert state['totalCrime'] == 297666 and state['crime2022'] == 320274
    assert state['sourceCertified'] and 'REPOSITORY_SOURCE_ONLY' not in state['quality']
    assert client.get('/api/temporal/population/telangana?year=2011').json['observations'][0]['availability'] == 'unavailable'
    neighborhood = client.get('/api/graph/delhi?year=2024').json
    assert neighborhood['links'] and len(neighborhood['nodes']) <= 80 and len(neighborhood['links']) < 200
    app.extensions['database'].close()
    legacy = create_app(ApplicationConfig(reader_mode='legacy', recovery_config_path=str(config_path)))
    legacy_client = legacy.test_client()
    assert legacy_client.get('/health/ready').status_code == 200
    assert legacy_client.get('/api/dashboard/kpis').json['totalCrime'] == 5824946
    assert legacy_client.get('/api/dashboard/kpis?year=2024').status_code == 409
    assert legacy_client.get('/api/data/metadata').json['yearSelectionSupported'] is False
    ranking = client.get('/api/dashboard/total-crime').json
    assert all(r['year'] == 2024 and r['field'] == 'totalCrime' for r in ranking)
    legacy.extensions['database'].close()
    record = {'protectedAssets':assets, 'originalBackupSha256':old_backups, 'graph':graph,
              'totalNodes':actual_nodes, 'totalRelationships':actual_edges, 'syntheticPrimaryEntities':synthetic,
              'annualNationalMetrics':annual, 'metadata':metadata, 'primaryReady':ready.json,
              'experimental2022ModelSamples':predictions, 'newerYearModelRejected':True,
              'legacyReaderReady':True, 'legacy2022Total':5824946,
              'delhi2024Neighborhood':{'nodes':len(neighborhood['nodes']), 'relationships':len(neighborhood['links'])},
              'paidAICalls':0, 'phase6Started':False, 'phase5Committed':False, 'phase5Pushed':False}
    write_json(ROOT / 'phase5/evidence/final-verification.json', record)
    print('Primary: 1863 nodes / 6564 relationships; 2020-2024 reconciled; originals/backups/model preserved; explicit legacy rollback ready.')


if __name__ == '__main__':
    main()
