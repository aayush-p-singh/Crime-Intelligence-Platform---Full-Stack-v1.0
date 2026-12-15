import copy
import json
from pathlib import Path
import pytest
from phase5.plan import build_plan
from phase6.revisions import successor,save_plan,load_plan
from phase6.operations import candidate,review,find,publish
from phase6.state import State


@pytest.fixture(scope='module')
def base():return build_plan()


def correction(base):
    n=copy.deepcopy(next(n for n in base['nodes'] if n['label']=='CrimeObservation' and n['properties']['revisionId']==base['modernRevisionId'] and n['properties']['metricType']=='registered_cases' and n['properties']['sourceAuthority']=='government-source'))
    n['properties']['value']+=1
    return n


def test_correction_requires_exact_review_and_retains_history(base,tmp_path):
    plan,policy=successor(base,[correction(base)],[],registry_hash='reviewed')
    assert policy['reviewReasons']==['correction-to-accepted-values']
    prior={n['properties']['id']:n for n in plan['nodes']}
    assert all(prior[n['properties']['id']]==n for n in base['nodes'] if n['label']!='GraphSchema')
    state=State(tmp_path);row=candidate(state,plan,base,policy)
    assert row['status']=='awaiting-review'
    review(state,row['hash'],True)
    assert find(state,row['hash'])['approval']==plan['planSha256']


def test_changed_approved_plan_is_quarantined(base,tmp_path):
    plan,policy=successor(base,[correction(base)],[],registry_hash='reviewed')
    state=State(tmp_path);row=candidate(state,plan,base,policy);review(state,row['hash'],True)
    path=Path(row['path']);data=json.loads(path.read_text());data['planSha256']='altered';path.write_text(json.dumps(data))
    with pytest.raises(ValueError):find(state,row['hash'])
    assert state.rows('candidates')[0]['approval'] is None
    assert state.rows('candidates')[0]['status']=='quarantined'


def test_changed_artifact_invalidates_approval(base,tmp_path):
    import hashlib
    artifact=tmp_path/'evidence.csv';artifact.write_bytes(b'fixture')
    plan,policy=successor(base,[correction(base)],[],registry_hash='reviewed')
    state=State(tmp_path/'journal');row=candidate(state,plan,base,policy,artifacts=[{'path':str(artifact),'sha256':hashlib.sha256(b'fixture').hexdigest()}])
    review(state,row['hash'],True);artifact.write_bytes(b'changed')
    with pytest.raises(ValueError):find(state,row['hash'])
    assert state.rows('candidates')[0]['approval'] is None


def test_rejection_cannot_be_published(base,tmp_path):
    plan,policy=successor(base,[correction(base)],[],registry_hash='reviewed')
    state=State(tmp_path);row=candidate(state,plan,base,policy)
    review(state,row['hash'],False)
    assert find(state,row['hash'])['status']=='rejected'


def test_incomplete_new_period_rejected(base):
    from phase4.plan import identity
    n=correction(base);p=n['properties'];p['referenceYear']=2044
    p['logicalKey']=identity('metric',p['jurisdictionId'],2044,p['metricType'],p['categoryId'])
    with pytest.raises(ValueError,match='Incomplete'):successor(base,[n],[],registry_hash='reviewed')


def test_synthetic_authority_cannot_claim_government(base):
    n=correction(base);n['properties']['sourceAuthority']='synthetic-test-only'
    with pytest.raises(ValueError):successor(base,[n],[],registry_hash='reviewed',synthetic=False)
