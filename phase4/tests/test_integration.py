import copy
import json
import uuid
from dataclasses import replace
import pytest
from neo4j.exceptions import ConstraintError
from recovery.assets import ROOT,ARTIFACTS,write_json
from recovery.graph import read_config,connect,verify_identity
from phase4.graph import migrate,verify,compare,stored_graph,legacy_integrity
from phase4.operations import rollback_isolated
from phase4.plan import build_plan,counts
from phase4.reader import TemporalReader,TemporalIntegrityError
from phase4.tests.fixtures import fixture_revision,finalize


def test_actual_schema_dryrun_repeat_and_reconciliation(temporal_path,temporal_db):
    before=verify(temporal_path)
    dry=migrate(temporal_path)
    repeat=migrate(temporal_path,apply=True)
    assert dry['writes'] is False and repeat['writes'] is False and repeat['idempotent']
    assert verify(temporal_path)==before
    assert before['schema']['uniquenessConstraints']==13 and before['schema']['periodIndexes']==2
    reader=TemporalReader(temporal_db)
    rows=reader.compatibility_states()
    assert [sum(r[f'crime{y}'] for r in rows) for y in (2020,2021,2022)]==[6601285,6096310,5824946]
    assert sum(r['womenCrime'] for r in rows)==445256


def test_readers_and_existing_public_contracts_identical(temporal_app):
    from app import create_app
    fixture=json.loads((ROOT/'phase4/evidence/phase3-api-fixtures.json').read_text(encoding='utf-8'))
    from phase4.preflight import stable
    config=temporal_app.extensions['app_config']
    legacy=create_app(replace(config,reader_mode='legacy'))
    try:
        for path,wanted in fixture.items():
            if path=='/api/graph/delhi':continue  # The graph intentionally now exposes real topology.
            current=temporal_app.test_client().get(path);old=legacy.test_client().get(path)
            assert current.status_code==old.status_code==200,path
            assert stable(current.json)==stable(old.json)==wanted,path
            assert current.headers['X-Crime-Intel-Reader']=='temporal' and old.headers['X-Crime-Intel-Reader']=='legacy'
        assert temporal_app.test_client().get('/health/ready').json['readerMode']=='temporal'
        legacy_graph=legacy.test_client().get('/api/graph/delhi').json
        assert legacy_graph['links']==[] and legacy_graph['persistedRelationshipCount']==1297
        assert 'Legacy State projection' in legacy_graph['notice']
    finally:legacy.extensions['database'].close()


def test_true_graph_and_lineage(temporal_db):
    reader=TemporalReader(temporal_db);graph=reader.graph('delhi')
    assert len(graph['nodes'])==19 and graph['links']
    assert {'Jurisdiction','CrimeObservation','PopulationObservation','CrimeCategory','BoundaryVersion','SourceRelease','DatasetRevision'}=={n['group'] for n in graph['nodes']}
    assert all(r['source'] in {n['id'] for n in graph['nodes']} and r['target'] in {n['id'] for n in graph['nodes']} for r in graph['links'])
    o=reader.observations('delhi',year=2022,metric='registered_cases',category='ci:category:women-crime')[0]
    lineage=reader.lineage(o['id'])
    assert o['value']==14247 and [s['artifact'] for s in lineage['sources']]==['data/women_crime_statewise.csv']
    assert lineage['publicationDate'] is None and lineage['sourceUrls']==[]
    assert 'women_lines' not in o['sourceLocator'] and 'csvLines' in o['sourceLocator']


def test_period_category_population_and_boundaries(temporal_db):
    reader=TemporalReader(temporal_db)
    assert reader.periods()==[2020,2021,2022]
    assert reader.periods(category='ci:category:women-crime')==[2022]
    assert reader.observations('delhi',year=2023)==[]
    rows=reader.compare('Bihar','Delhi',year=2022)
    assert [r['jurisdiction']['canonicalName'] for r in rows]==['bihar','delhi']
    assert [r['value'] for r in rows]==[347835,320274]
    assert reader.population('telangana',year=2011)[0]['availability']=='unavailable'
    assert 'value' not in reader.population('ladakh',year=2011)[0]
    assert reader.population('delhi',year=2022)[0]['value']==21100000
    assert reader.derived_rate('delhi',year=2022)==320274/21100000*100000
    assert reader.derived_rate('andhra pradesh',year=2022,population_year=2011) is None
    assert any(b['verificationStatus']=='incompatible-with-2022' for b in reader.boundaries('jammu & kashmir'))
    assert len(reader.categories())==2


@pytest.mark.parametrize('mutation',['count-type','orphan-edge','duplicate-edge','legacy-change','foreign-node','bad-direction','missing-timestamp','timezone-missing'])
def test_integrity_rejects_corruption_without_replacing_it(temporal_path,mutation):
    plan=build_plan();observation=next(n['properties'] for n in plan['nodes'] if n['label']=='CrimeObservation' and n['properties']['metricType']=='registered_cases')
    config=read_config(temporal_path)
    with connect(config) as driver,driver.session(database='neo4j') as session:
        tx=session.begin_transaction()
        try:
            if mutation=='count-type':tx.run('MATCH (n:CrimeObservation {id:$id}) SET n.value=$value',id=observation['id'],value=float(observation['value'])).consume()
            elif mutation=='orphan-edge':tx.run('MATCH ()-[r:DERIVED_FROM]->() WHERE r.id=$id DELETE r',id=next(r['id'] for r in plan['relationships'] if r['source']==observation['id'] and r['type']=='DERIVED_FROM')).consume()
            elif mutation=='duplicate-edge':tx.run('MATCH (a)-[r:DERIVED_FROM]->(b) WHERE a.id=$id CREATE (a)-[:DERIVED_FROM {id:$extra,owner:$owner}]->(b)',id=observation['id'],extra='synthetic-test-only-duplicate',owner=plan['owner']).consume()
            elif mutation=='legacy-change':tx.run('MATCH (s:State {name:$name}) SET s.totalCrime=$value',name='delhi',value=0).consume()
            elif mutation=='foreign-node':tx.run('CREATE (:UnrelatedTestEntity {notice:$notice})',notice='synthetic-test-only').consume()
            elif mutation=='bad-direction':tx.run('MATCH (a)-[:DERIVED_FROM]->(b) WHERE a.id=$id CREATE (b)-[:DERIVED_FROM {id:$extra,owner:$owner}]->(a)',id=observation['id'],extra='synthetic-test-only-reverse',owner=plan['owner']).consume()
            elif mutation=='missing-timestamp':tx.run('MATCH (n:CrimeObservation {id:$id}) REMOVE n.ingestedAt',id=observation['id']).consume()
            elif mutation=='timezone-missing':tx.run('MATCH (n:CrimeObservation {id:$id}) SET n.ingestedAt=$stamp',id=observation['id'],stamp='2022-01-01T00:00:00').consume()
            with pytest.raises(ValueError):compare(tx,plan)
        finally:tx.rollback()
    assert verify(temporal_path)['complete']


def test_database_uniqueness_enforced(temporal_path):
    plan=build_plan();config=read_config(temporal_path)
    with connect(config) as driver,driver.session(database='neo4j') as session:
        with pytest.raises(ConstraintError):
            session.run('CREATE (:TemporalEntity {id:$id,owner:$owner})',id=plan['nodes'][0]['properties']['id'],owner=plan['owner']).consume()
        r=next(r for r in plan['relationships'] if r['type']=='DERIVED_FROM')
        with pytest.raises(ConstraintError):
            session.run('MATCH (a:TemporalEntity {id:$a}),(b:TemporalEntity {id:$b}) CREATE (a)-[:DERIVED_FROM {id:$id,owner:$owner}]->(b)',a=r['source'],b=r['target'],id=r['id'],owner=plan['owner']).consume()


def test_fail_closed_target_and_conflicting_plan(temporal_path):
    plan=build_plan();changed=copy.deepcopy(plan)
    node=next(n['properties'] for n in changed['nodes'] if n['label']=='CrimeCategory');node['definition']='conflicting test description';finalize(changed)
    with pytest.raises(ValueError):migrate(temporal_path,apply=True,_test_plan=changed)
    with pytest.raises(ValueError):migrate(ROOT/'.recovery-local/primary.local.json',_test_plan=plan)
    with pytest.raises(ValueError):migrate(ROOT/'.recovery-local/test.local.json',apply=True)
    with pytest.raises(ValueError):migrate(apply=True)
    assert migrate()['targetChecked'] is False


def test_atomic_failure_interrupted_recovery_and_reader_rollback(temporal_path,temporal_db):
    from phase4.queries import ACTIVE
    plan=build_plan()
    first=rollback_isolated(temporal_path)
    assert first['legacy']['propertiesUnchanged']
    with pytest.raises(TemporalIntegrityError):TemporalReader(temporal_db).active()
    def interrupt(tx):raise RuntimeError('Synthetic migration interruption')
    with pytest.raises(RuntimeError):migrate(temporal_path,apply=True,_after_write=interrupt)
    config=read_config(temporal_path)
    with connect(config) as driver,driver.session(database='neo4j') as session:
        assert session.run('MATCH (n:TemporalEntity) RETURN count(n) AS n').single()['n']==0
        # Simulate a known, exactly matching partial import with no published marker.
        jurisdiction=next(n for n in plan['nodes'] if n['label']=='Jurisdiction')
        session.run('CREATE (j:TemporalEntity:Jurisdiction) SET j=$props,j.ingestedAt=$stamp',props=jurisdiction['properties'],stamp='2026-12-08T00:00:00+00:00').consume()
    assert migrate(temporal_path)['before']['existingManagedNodes']==1
    assert migrate(temporal_path,apply=True)['after']['complete']
    assert verify(temporal_path)['legacy']['propertiesUnchanged']
    write_json(ROOT/'phase4/evidence/atomic-rollback.json',{'transactionFailureRolledBack':True,'knownPartialImportResumed':True,'readerRefusedUnpublishedGraph':True,'isolatedRollbackPreservedLegacyStates':True})


def test_candidate_conflict_revision_and_extra_year_are_isolated(temporal_path,temporal_db):
    base=build_plan();candidate,candidate_id=fixture_revision(base,candidate=True)
    with connect(read_config(ROOT/'.recovery-local/primary.local.json')) as driver,driver.session(database='neo4j') as session:
        nodes,edges=stored_graph(session)
        primary_before=({n['properties']['id']:n for n in nodes},{e['id']:e for e in edges})
    published=None
    try:
        migrate(temporal_path,apply=True,_test_plan=candidate)
        published=candidate
        reader=TemporalReader(temporal_db)
        assert reader.observations('delhi',year=2022,category='ci:category:ipc-sll-total',metric='registered_cases')[0]['value']==320274
        assert reader.observations('delhi',year=2022,category='ci:category:ipc-sll-total',metric='registered_cases',revision=candidate_id)[0]['value']==320300
        full,new_id=fixture_revision(candidate)
        migrate(temporal_path,apply=True,_test_plan=full);published=full
        assert migrate(temporal_path,apply=True,_test_plan=full)['idempotent']
        assert reader.periods()==[2020,2021,2022,2023]
        assert reader.observations('delhi',year=2023)[0]['value']==321000
        assert reader.observations('delhi',year=2022,metric='registered_cases',category='ci:category:ipc-sll-total',revision=base['activeRevisionId'])[0]['value']==320274
        assert reader.trend('delhi')['yearOverYear'][-1]['fromYear']==2022
        assert reader.trend('delhi')['yearOverYear'][-1]['percent']==(321000-320300)/320300*100
        assert reader.lineage(reader.observations('delhi',year=2023)[0]['id'])['sources'][0]['publicationDate']=='2099-06-01'
        assert len(reader.revisions())==3 and sum(r['currentlyAccepted'] for r in reader.revisions())==1
        assert len({n['label'] for n in full['nodes']})==len({n['label'] for n in base['nodes']})
        assert not any('crime2023' in n['properties'] for n in full['nodes'])
        # Later accepted phases contain real post-2022 evidence. Assert exact primary
        # preservation and absence of synthetic fixtures, rather than an obsolete year cap.
        with connect(read_config(ROOT/'.recovery-local/primary.local.json')) as driver,driver.session(database='neo4j') as session:
            nodes,edges=stored_graph(session)
            assert ({n['properties']['id']:n for n in nodes},{e['id']:e for e in edges})==primary_before
            assert session.run('MATCH (o:CrimeObservation) WHERE o.sourceAuthority=$authority RETURN count(o) AS n',authority='synthetic-test-only').single()['n']==0
        write_json(ROOT/'phase4/evidence/revision-extensibility.json',{'isolatedRole':'temporal-test','syntheticOnly':True,'additionalYear':2023,'fixtureValue':321000,'fixturePublicationYear':2099,'reportingYearIndependentOfPublicationYear':True,'priorHistoricalValue':320274,'explicitCorrectionValue':320300,'revisionsPreserved':3,'acceptedRevisionCount':1,'newFixedYearProperties':0,'schemaLabelsUnchanged':True,'conflictingProvisionalRevisionDidNotReplaceAcceptedValue':True})
    finally:
        if published is not None:rollback_isolated(temporal_path,test_plan=published)
        migrate(temporal_path,apply=True)


def test_temporal_api_cio_auth_and_model(temporal_app):
    from phase3.tests.test_api import ask
    client=temporal_app.test_client()
    assert client.post('/api/officer',json={'message':'Delhi','conversationId':str(uuid.uuid4())}).status_code==401
    conversation=str(uuid.uuid4())
    r=ask(client,'Delhi registered crimes in 2022',conversation=conversation)
    assert r.status_code==200 and '320,274' in r.json['reply']
    assert r.json['evidence']['readerMode']=='temporal' and r.json['evidence']['acceptedRevisionId']
    assert '266,070' in ask(client,'And 2020?',conversation=conversation).json['reply']
    assert ask(client,'Latest crime news today').json['intent']=='LIVE_INTELLIGENCE'
    assert client.get('/api/predict/nagaland').json['risk']=='Low'
    observations=client.get('/api/temporal/observations/delhi?year=2022&metric=registered_cases').json['observations']
    assert {o['value'] for o in observations}=={320274,14247}
    assert client.get('/api/temporal/observations/delhi?year=2023').json['available'] is False
    assert client.get('/api/temporal/observations/delhi?year=bad').status_code==400
    assert client.get('/api/temporal/lineage/'+observations[0]['id']).status_code==200
    assert client.get('/api/temporal/trend/delhi').json['history'][0]['value']==266070
    assert client.get('/api/temporal/periods').json['years']==[2020,2021,2022]


def test_explicit_legacy_rollback_works_when_temporal_evidence_is_damaged(temporal_path,temporal_app):
    from app import create_app
    config=read_config(temporal_path)
    identifier=next(n['properties']['id'] for n in build_plan()['nodes'] if n['label']=='CrimeObservation')
    legacy=create_app(replace(temporal_app.extensions['app_config'],reader_mode='legacy'))
    with connect(config) as driver,driver.session(database='neo4j') as session:
        stamp=session.run('MATCH (n:CrimeObservation {id:$id}) RETURN n.ingestedAt AS stamp',id=identifier).single()['stamp']
        session.run('MATCH (n:CrimeObservation {id:$id}) REMOVE n.ingestedAt',id=identifier).consume()
        try:
            assert temporal_app.test_client().get('/health/ready').status_code==503
            assert temporal_app.test_client().get('/map-data').status_code==503
            assert legacy.test_client().get('/health/ready').status_code==200
            assert legacy.test_client().get('/api/dashboard/kpis').json['totalCrime']==5824946
        finally:
            session.run('MATCH (n:CrimeObservation {id:$id}) SET n.ingestedAt=$stamp',id=identifier,stamp=stamp).consume()
            legacy.extensions['database'].close()
    assert temporal_app.test_client().get('/health/ready').status_code==200
    write_json(ROOT/'phase4/evidence/reader-rollback.json',{'damagedTemporalReaderReadiness':503,'damagedTemporalMetrics':503,'explicitLegacyReaderReadiness':200,'legacyHistoricalTotal':5824946,'temporalEvidenceRestored':True})
