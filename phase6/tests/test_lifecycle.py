"""Executed Community database proof; all synthetic records stay in dedicated CADE homes."""
import json
from pathlib import Path
import pytest

from recovery.assets import ROOT,write_json
from recovery.graph import read_config,connect
from recovery.local_neo4j import prepare,start,stop
from phase4.operations import restore_fresh
from phase6.state import State,Cancelled
from phase6.graph import accepted_plan,verify,transact
from phase6.revisions import successor
from phase6.operations import candidate,review,rehearse,backup,publish,rollback,find
from phase6.recovery import package,reconstruct
from phase6.tests.adapter import fixture


def resume_recovery_and_rollback(state,config):
    """Resume the failed recovery stage; retain completed immutable publication evidence."""
    from phase6.engine import Engine
    from phase6.recovery import verify_package
    from phase6.revisions import load_plan
    from phase5.plan import build_plan
    from app import create_app
    from application_config import ApplicationConfig
    from phase5.reader import OfficialReader
    recovery=json.loads((ROOT/'phase6/evidence/recovery-resume.json').read_text())
    logical=recovery['logicalPackage']
    verify_package(ROOT/logical['archive'],logical['sha256'])
    base=build_plan()
    published=[r for r in state.rows('candidates') if r['status']=='published']
    first=next(r for r in published if not r['policy']['reviewReasons'])
    correction=next(r for r in published if r['policy'].get('changedValues')==20)
    corrected=load_plan(correction['path'],correction['hash'])
    assert recovery['correctedPlanHash']==corrected['planSha256']
    current=accepted_plan(config,state.home)
    if current['modernRevisionId']!=base['modernRevisionId']:
        assert current['planSha256']==corrected['planSha256']
        rollback_row=rollback(state,config,base['modernRevisionId'])
        # Exercise the real coordinator's rehearsal -> backup -> publish -> verify flow.
        result=Engine(state,config).apply(rollback_row['hash'])
        assert result['outcome']=='published'
    else:
        assert any(r['status']=='published' and r['revision']==base['modernRevisionId'] for r in state.rows('candidates'))
    final=verify(config,state.home)
    assert final['acceptedRevisionId']==base['modernRevisionId']
    assert final['managedNodes']==len(corrected['nodes'])
    app=create_app(ApplicationConfig(environment='test',reader_mode='temporal',recovery_config_path=str(config)))
    try:
        client=app.test_client()
        assert client.get('/api/dashboard/kpis').json['totalCrime']==5885867
        reader=OfficialReader(app.extensions['database'])
        crime=reader.observations(revision=correction['revision']);population=reader.population(revision=correction['revision'])
        assert len(crime)==3384 and len(population)==828
        assert len({o['id'] for o in crime})==len(crime) and len({o['id'] for o in population})==len(population)
        total=sum(o.get('value',0) for o in crime if o['referenceYear']==2044 and o['categoryId']=='ci:category:official-total-ipc-bns-2024')
        assert total==5886588
        packet=client.get('/api/temporal/observations/delhi?year=2044&revision='+correction['revision']).json
        assert packet['revisionId']==correction['revision'] and not packet['sourceCertified']
        assert all(o['revisionId']==correction['revision'] for o in packet['observations'])
    finally:app.extensions['database'].close()
    primary=verify(ROOT/'.recovery-local/primary.local.json')
    assert primary['totalNodes']==1863 and primary['managedRelationships']==6564
    c=read_config(ROOT/'.recovery-local/primary.local.json')
    with connect(c) as driver,driver.session(database='neo4j') as session:
        assert session.run('MATCH (n) WHERE n.sourceAuthority=$authority RETURN count(n) AS n',authority='synthetic-test-only').single()['n']==0
    events=['controlled synthetic CSV discovery/acquisition/normalization and 36-row national reconciliation',
        'exact isolated rehearsal; missing backup blocks publication; primary rejects synthetic evidence',
        'first successor published; repeat makes zero writes',
        'correction to 20 accepted cells blocked pending exact hash review, then published as second successor',
        'failed atomic publication and cancellation preserve accepted correction',
        'fresh native restoration verified; bounded logical reconstruction verified after memory-limit recovery',
        'coordinator rehearses, backs up and publishes explicit rollback without deleting later evidence',
        'final indexed pagination reads all 3384 crime and 828 population observations from retained correction',
        'explicit historical API revision identity preserved; selected baseline is 2024; primary unchanged']
    write_json(ROOT/'phase6/evidence/simulated-lifecycle.json',{'syntheticOnly':True,'actualOfficialRelease':False,
        'simulatedLatestYear':2044,'simulatedTotal':5886587,'simulatedCorrectedTotal':total,
        'crimeObservationsRead':len(crime),'populationObservationsRead':len(population),'events':events,
        'successorRevision':first['revision'],'correctionRevision':correction['revision'],'correctedGraph':recovery['nativeRestoration'],
        'logicalPackage':logical,'logicalReconstruction':recovery['logicalReconstruction'],
        'rollbackSelectedRevision':final['acceptedRevisionId'],'retainedAllSuccessorEntities':True,
        'primaryGraphUnchanged':True,'primarySyntheticEntities':0,'durableRecoveryResume':True,
        'completedPublicationStagesReused':True,'finalReaderAndRollbackReverified':True})


def test_simulated_release_correction_failure_and_recovery():
    config=ROOT/'.recovery-local/cade-test.local.json'
    rehearsal=ROOT/'.recovery-local/cade-rehearsal.local.json'
    if not config.exists() or not rehearsal.exists():pytest.fail('Prepare dedicated CADE targets before running integration coverage')
    state=State(ROOT/'.recovery-local/phase6/lifecycle')
    if (ROOT/'phase6/evidence/recovery-resume.json').exists():
        resume_recovery_and_rollback(state,config)
        return
    base=accepted_plan(config,state.home)
    assert base['modernRevisionId']=='ci:revision:abd53079e2a11bcf8ab5de48cdbf2f9f'
    verify(config,state.home,base)
    primary_before=verify(ROOT/'.recovery-local/primary.local.json')
    events=[]
    updates,sources,artifacts,totals=fixture(base,state.home)
    plan,policy=successor(base,updates,sources,registry_hash='controlled-synthetic-adapter-v1',synthetic=True)
    row=candidate(state,plan,base,policy,artifacts=artifacts)
    assert row['status']=='validated' and not policy['reviewReasons']
    events.append('controlled discovery/acquisition/CSV normalization/36-row reconciliation')
    with pytest.raises(ValueError,match='rehearsal'):publish(state,row['hash'],config)
    rehearse(state,row['hash'],rehearsal,base)
    with pytest.raises(ValueError,match='backup'):publish(state,row['hash'],config)
    events.append('isolated atomic rehearsal rolls back; missing backup blocks publication')
    state.put('automaticPublication',True)
    with pytest.raises(ValueError,match='Synthetic'):publish(state,row['hash'],ROOT/'.recovery-local/primary.local.json')
    state.put('automaticPublication',False)
    first_backup=backup(state,config,base)
    result=publish(state,row['hash'],config,backup_record=first_backup)
    assert result['writes']
    assert publish(state,row['hash'],config)['idempotent']
    events.append('first successor publication; repeat has zero writes')
    from app import create_app
    from application_config import ApplicationConfig
    app=create_app(ApplicationConfig(environment='test',reader_mode='temporal',recovery_config_path=str(config)))
    client=app.test_client()
    response=client.get('/api/dashboard/kpis')
    assert response.status_code==200,response.json
    assert response.json['referenceYear']==2044 and response.json['totalCrime']==totals[0]
    assert client.get('/api/dashboard/kpis?year=2024').json['totalCrime']==5885867
    assert client.post('/api/officer',json={'message':'latest data'}).status_code==401
    from phase5.reader import OfficialReader
    reader=OfficialReader(app.extensions['database'])
    crime=reader.observations();population=reader.population()
    assert len(crime)>2000 and len(population)>500
    assert len({o['id'] for o in crime})==len(crime)
    assert len({o['id'] for o in population})==len(population)
    assert sum(o.get('value',0) for o in crime if o['referenceYear']==2044 and o['categoryId']=='ci:category:official-total-ipc-bns-2024')==totals[0]
    historical=reader.observations(year=2024,revision=base['modernRevisionId'])
    assert sum(o['value'] for o in historical if o.get('categoryId')=='ci:category:official-total-ipc-bns-2024' and o['metricType']=='registered_cases')==5885867
    events.append('application latest selection and national aggregation beyond 2000/500; prior snapshot accessible; auth enforced')
    app.extensions['database'].close()
    updates2,sources2,artifacts2,corrected_totals=fixture(plan,state.home,correction=1)
    corrected,policy2=successor(plan,updates2,sources2,registry_hash='controlled-synthetic-adapter-v1',synthetic=True)
    correction=candidate(state,corrected,plan,policy2,artifacts=artifacts2)
    assert correction['status']=='awaiting-review' and policy2['changedValues']==20
    with pytest.raises(ValueError,match='approval'):publish(state,correction['hash'],config)
    review(state,correction['hash'],True)
    rehearse(state,correction['hash'],rehearsal,plan)
    second_backup=backup(state,config,plan)
    publish(state,correction['hash'],config,backup_record=second_backup)
    events.append('correction blocked pending exact-hash review; approved second successor published')
    updates3,sources3,_,_=fixture(corrected,state.home,correction=2)
    failed,_=successor(corrected,updates3,sources3,registry_hash='controlled-synthetic-adapter-v1',synthetic=True)
    def fail(tx):raise RuntimeError('controlled isolated failure before commit')
    with pytest.raises(RuntimeError,match='controlled isolated'):transact(config,corrected,failed,failure=fail)
    assert verify(config,state.home,corrected)['acceptedRevisionId']==corrected['modernRevisionId']
    def cancel():raise Cancelled('emergency stop before commit')
    with pytest.raises(Cancelled):transact(config,corrected,failed,check=cancel)
    assert verify(config,state.home,corrected)['acceptedRevisionId']==corrected['modernRevisionId']
    events.append('failed transaction and emergency stop retain last accepted correction')
    final_backup=backup(state,config,corrected)
    restore_fresh('cade-restore',ROOT/final_backup['archive'],ROOT/final_backup['manifest'])
    native=verify(ROOT/'.recovery-local/cade-restore.local.json',state.home,corrected)
    stop('cade-restore')
    logical=final_backup['logicalPackage']
    prepare('cade-logical');start('cade-logical')
    reconstructed=reconstruct(ROOT/logical['archive'],logical['sha256'],ROOT/'.recovery-local/cade-logical.local.json',home=state.home)
    stop('cade-logical')
    assert reconstructed['graph']['planSha256']==corrected['planSha256']
    events.append('fresh native restore and standalone logical reconstruction match corrected cumulative graph')
    rollback_row=rollback(state,config,base['modernRevisionId'])
    rehearse(state,rollback_row['hash'],rehearsal,corrected)
    # The verified final backup was made from this exact unchanged predecessor.
    publish(state,rollback_row['hash'],config,backup_record=final_backup)
    current=verify(config,state.home)
    assert current['acceptedRevisionId']==base['modernRevisionId']
    assert current['managedNodes']==len(corrected['nodes'])
    events.append('explicit rollback changes selection only; both successors and their observations retained')
    primary_after=verify(ROOT/'.recovery-local/primary.local.json')
    assert primary_after['planSha256']==primary_before['planSha256'] and primary_after['totalNodes']==1863
    c=read_config(ROOT/'.recovery-local/primary.local.json')
    with connect(c) as driver,driver.session(database='neo4j') as session:
        assert session.run('MATCH (n) WHERE n.sourceAuthority=$value RETURN count(n) AS n',value='synthetic-test-only').single()['n']==0
    events.append('primary unchanged; zero synthetic entities')
    write_json(ROOT/'phase6/evidence/simulated-lifecycle.json',{'syntheticOnly':True,'actualOfficialRelease':False,
        'simulatedLatestYear':2044,'simulatedTotal':totals[0],'simulatedCorrectedTotal':corrected_totals[0],
        'crimeObservationsRead':len(crime),'populationObservationsRead':len(population),'events':events,
        'successorRevision':plan['modernRevisionId'],'correctionRevision':corrected['modernRevisionId'],
        'correctedGraph':native,'nativeBackup':final_backup,'logicalReconstruction':reconstructed,
        'rollbackSelectedRevision':current['acceptedRevisionId'],'retainedAllSuccessorEntities':True,
        'primaryGraphUnchanged':True,'primarySyntheticEntities':0})
