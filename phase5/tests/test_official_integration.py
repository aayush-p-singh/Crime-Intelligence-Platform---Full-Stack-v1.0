import json
import os

import pytest
from recovery.assets import ROOT
from phase5.graph import ingest, verify, cleanup_test, unpublish_test
from phase5.plan import MODERN_SCHEMA, build_plan


@pytest.fixture(scope='module')
def modern_path():
    path = ROOT/'.recovery-local/temporal-test.local.json'
    assert os.getenv('CRIME_INTEL_TEMPORAL_TEST_CONFIG')
    yield path
    cleanup_test(path)


def test_atomic_candidate_and_publication_failure(modern_path):
    def fail(tx): raise RuntimeError('intentional-isolated-failure')
    with pytest.raises(RuntimeError): ingest(modern_path, apply=True, _failure=fail)
    assert verify(modern_path, require_published=False)['stage'] == 'baseline'
    dry = ingest(modern_path)
    assert dry['mode']=='dry-run' and not dry['writes']
    assert ingest(modern_path, apply=True)['writes']
    assert verify(modern_path, require_published=False)['stage'] == 'candidate'
    from app import create_app
    from application_config import ApplicationConfig
    app = create_app(ApplicationConfig(environment='test', reader_mode='temporal', recovery_config_path=str(modern_path)))
    assert app.test_client().get('/api/dashboard/kpis').json['totalCrime'] == 5824946
    app.extensions['database'].close()
    with pytest.raises(RuntimeError): ingest(modern_path, apply=True, publish=True, _failure=fail)
    assert verify(modern_path, require_published=False)['stage'] == 'candidate'
    result = ingest(modern_path, apply=True, publish=True)
    assert result['writes'] and verify(modern_path)['stage']=='published'
    assert ingest(modern_path, apply=True, publish=True)['idempotent']


@pytest.fixture
def client(modern_path):
    from app import create_app
    from application_config import ApplicationConfig
    from phase3.tests.support import ISSUER, verifier
    config = ApplicationConfig(environment='test',reader_mode='temporal',recovery_config_path=str(modern_path),auth_url=ISSUER,auth_public_key='test-public-key',request_limit=100)
    app = create_app(config,auth_verifier=verifier(config))
    yield app.test_client()
    app.extensions['database'].close()


@pytest.mark.parametrize('year,total,women', [(2020,6601285,None),(2021,6096310,None),(2022,5824946,445256),(2023,6241569,448211),(2024,5885867,441534)])
def test_year_specific_metrics(client, year, total, women):
    r=client.get('/api/dashboard/kpis?year='+str(year))
    assert r.status_code==200, r.json
    assert r.json['totalCrime']==total and r.json['totalWomenCrime']==women
    assert r.json['referenceYear']==year
    if year==2023: assert r.json['derivedCrimeRate'] is None


def test_latest_metadata_lineage_graph_and_filters(client):
    meta=client.get('/api/data/metadata').json
    assert meta['availableYears']==[2020,2021,2022,2023,2024] and meta['latestAcceptedYear']==2024
    assert '.recovery-local' not in json.dumps(meta) and 'C:\\' not in json.dumps(meta)
    r=client.get('/api/state/delhi').json
    assert r['totalCrime']==297666 and r['crime2022']==320274 and r['referenceYear']==2024
    assert client.get('/api/dashboard/kpis?year=2025').status_code==404
    assert client.get('/api/dashboard/kpis?year=banana').status_code==400
    graph=client.get('/api/graph/delhi?year=2024').json
    assert graph['links'] and len(graph['nodes'])<=80 and len(graph['links'])<200
    lineage=client.get('/api/temporal/lineage/'+r['sourceObservationId']).json
    assert lineage['sourceUrls'] and lineage['sources'][0]['sourceAuthority']=='government-source'
    assert client.get('/api/graph/delhi?category=invalid').status_code in (400,503)


def test_reports_and_model_protection(client):
    for scope in ('','delhi','delhi|bihar'):
        packet=client.get('/api/report',query_string={'year':2024,**({'states':scope} if scope else {})}).json
        assert packet['referencePeriod']=='2024' and packet['sourceUrls'] and packet['metrics']['coverage']['complete']
    assert client.get('/api/predict/delhi?year=2024').status_code==400
    assert client.get('/api/predict/delhi?year=2022').json['status']=='experimental'
    assert client.post('/api/officer',json={'message':'latest crime data'}).status_code==401


def test_cio_selected_latest_and_unavailable(client):
    from phase3.tests.support import token
    headers={'Authorization':'Bearer '+token()}
    for text,expected in [('latest crime statistics','2024'),('Delhi crime 2023','344,263'),('crime 2025','unavailable'),('Delhi census population 2011','16,787,941')]:
        r=client.post('/api/officer',json={'message':text,'conversationId':'04d4d5a1-a56c-422c-a21b-1b561099e375'},headers=headers)
        assert r.status_code==200, r.json
        assert expected.lower() in r.json['reply'].lower()


def test_explicit_rollback_retains_evidence(modern_path):
    before=verify(modern_path)
    result=unpublish_test(modern_path)
    assert result['stage']=='candidate'
    assert result['totalNodes']==before['totalNodes']-1
    ingest(modern_path,apply=True,publish=True)
    assert verify(modern_path)['totalNodes']==before['totalNodes']


def test_conflicting_stored_revision_cannot_be_reapplied(modern_path):
    from recovery.graph import read_config, connect
    config = read_config(modern_path)
    plan = build_plan()
    observation = next(n['properties'] for n in plan['nodes'] if n['label']=='CrimeObservation' and n['properties']['revisionId']==plan['modernRevisionId'] and n['properties']['metricType']=='registered_cases')
    with connect(config) as driver, driver.session(database='neo4j') as session:
        session.run('MATCH (n:CrimeObservation {id:$id}) SET n.value=$value',id=observation['id'],value=observation['value']+1).consume()
        try:
            with pytest.raises(ValueError): ingest(modern_path,apply=True,publish=True)
        finally:
            session.run('MATCH (n:CrimeObservation {id:$id}) SET n.value=$value',id=observation['id'],value=observation['value']).consume()
    assert verify(modern_path)['stage']=='published'
