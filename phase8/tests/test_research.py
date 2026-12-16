"""Synthetic deterministic software fixtures only; not real forecasting evidence."""
import copy
import json
import math

import pytest

from phase8.dataset import build, verify, feasibility, extract
from phase8.evaluation import evaluate, folds, metrics, eligibility
from phase8.models import fit, predict
from phase8.registry import Registry, atomic


def snapshot():
    obs=[]
    for j in range(36):
        for y in range(2020,2023):
            obs.append({'id':f'o-{j}-{y}','logicalKey':f'k-{j}-{y}','jurisdictionId':f'j{j}',
                        'referenceYear':y,'categoryId':'software-fixture','boundaryId':f'b{j}',
                        'sourceArtifacts':['software-fixture'],'sourceAuthority':'retained-derived-source',
                        'value':(j+1)*(y-2018),'availability':'available','revisionId':'r1','metricType':'registered_cases'})
    return {'crimeRevisionId':'r1','demographicRevisionId':'d1','observations':obs,'populations':[],
            'categories':[{'id':'software-fixture','comparabilityStatus':'comparable-with-qualification'}],
            'jurisdictions':[{'id':f'j{j}','canonicalName':f'j{j}'} for j in range(36)],'sources':[{'id':'s1'}]}


def test_deterministic_dataset_cutoff_and_timestamp_exclusion():
    a=build(snapshot());b=build(snapshot())
    assert a['datasetSha256']==b['datasetSha256']
    assert len(build(snapshot(),2021)['payload']['rows'])==72
    with pytest.raises(ValueError):build(snapshot(),2025)
    a['payload']['rows'][0]['value']=0
    with pytest.raises(ValueError):verify(a)


@pytest.mark.parametrize('mutation',['mixed-revision','logical-duplicate','duplicate-cell','synthetic','boundary','negative'])
def test_invalid_dataset_refused(mutation):
    s=snapshot();o=s['observations'][0]
    if mutation=='mixed-revision':o['revisionId']='r2'
    if mutation=='logical-duplicate':s['observations'].append(o.copy())
    if mutation=='duplicate-cell':s['observations'].append({**o,'logicalKey':'different'})
    if mutation=='synthetic':o['sourceAuthority']='synthetic-test-only'
    if mutation=='boundary':del o['boundaryId']
    if mutation=='negative':o['value']=-1
    with pytest.raises(ValueError):build(s)


def test_missing_count_is_not_zero_or_imputed():
    s=snapshot();s['observations'][0].update(value=None,availability='unavailable')
    d=build(s);assert d['payload']['rows'][0]['value'] is None
    result=evaluate(d)
    assert result['results'][0]['status']=='excluded' and not result['artifacts']


def test_classification_and_boundary_changes_are_not_joined():
    d=build(snapshot());d['payload']['rows'][0]['boundaryId']='changed'
    from recovery.assets import content_hash
    d['datasetSha256']=content_hash(d['payload'])
    assert evaluate(d)['results'][0]['status']=='excluded'
    s=snapshot();s['categories'].append({'id':'new-definition'})
    s['observations'][0]['categoryId']='new-definition'
    d=build(s)
    assert len({r['categoryId'] for r in d['payload']['rows']})==2


def test_population_denominators_are_audited_but_not_used_as_features():
    s=snapshot();o=s['observations'][0]
    s['populations']=[{'jurisdictionId':o['jurisdictionId'],'referenceYear':2020,'boundaryId':o['boundaryId'],
                       'availability':'available','value':100,'revisionId':'r1'}]
    assert feasibility(s)[0]['compatibleTotalPopulationCells']==1
    s['populations'][0]['boundaryId']='different'
    assert feasibility(s)[0]['compatibleTotalPopulationCells']==0
    assert build(s)['payload']['demographicFeaturesUsed'] is False


def test_whole_year_holdouts_and_lag_only_preprocessing():
    rows=build(snapshot())['payload']['rows']
    for year,train,test in folds(rows):
        assert len(test)==36 and max(r['referenceYear'] for r in train)<year
    training=[r for r in rows if r['referenceYear']<2022]
    original=fit(training,'pooled_ridge')
    changed=copy.deepcopy(rows)
    for r in changed:
        if r['referenceYear']==2022:r['value']=10**9
    again=fit([r for r in changed if r['referenceYear']<2022],'pooled_ridge')
    assert original==again
    expected=sum(math.log1p((j+1)*2) for j in range(36))/36
    assert original['parameters']['mean']==pytest.approx(expected)


@pytest.mark.parametrize('method,expected',[('persistence',4),('historical_mean',3),('drift',5)])
def test_baseline_predictions(method,expected):
    model=fit(build(snapshot())['payload']['rows'],method)
    assert model['features']
    if method=='historical_mean':assert 'training-only' in model['features'][0]
    if method=='drift':assert 'first and last' in model['features'][0]
    assert predict(model,2023)['j0']==expected
    for invalid in (2022,2024,2026):
        with pytest.raises(ValueError):predict(model,invalid)


def test_metric_definitions_zeros_and_undefined_scales():
    m=metrics([0,10],[2,8],[0,2])
    assert m['mae']==2 and m['rmse']==2 and m['wape']==.4 and m['signedBias']==0
    assert m['mase']==1 and m['maseDefined']==1
    assert metrics([0],[0])['wape'] is None
    with pytest.raises(ValueError):metrics([1],[float('nan')])


def test_short_series_rejects_complex_method_and_release():
    s=snapshot();s['observations']=[o for o in s['observations'] if o['referenceYear']==2020]
    rows=build(s)['payload']['rows']
    with pytest.raises(ValueError):fit(rows,'pooled_ridge')
    result=evaluate(build(snapshot()))
    assert len(result['results'])==4
    assert all(not r['eligibility']['eligible'] for r in result['results'])
    assert not result['uncertainty']['available']


def test_registry_verifies_artifacts_dataset_and_refuses_real_ineligibility(tmp_path):
    d=build(snapshot());item=evaluate(d)['artifacts'][0];reg=Registry(tmp_path)
    identifier=reg.register(d,item)
    assert reg.register(d,item)==identifier
    assert reg.load(identifier)['modelId']==identifier
    with pytest.raises(ValueError):reg.transition(identifier,'approved',crime_revision='r1')
    path=reg.path(identifier);a=json.loads(path.read_text());a['manifest']['model']['series']['j0'][0]+=1;atomic(path,a)
    with pytest.raises(ValueError):reg.load(identifier)
    with pytest.raises(ValueError):reg.path('../escape')


def test_explicit_lifecycle_rollback_staleness_and_preservation(tmp_path,monkeypatch):
    # A simulated eligible result exercises lifecycle transport, never scientific evidence.
    d=build(snapshot());item=evaluate(d)['artifacts'][0]
    item['evaluation']['eligibility']={'eligible':True,'reasons':[],'policy':'software-fixture-only'}
    reg=Registry(tmp_path);identifier=reg.register(d,item)
    monkeypatch.setattr(reg,'releasable',lambda artifact:True)
    with pytest.raises(ValueError):reg.transition(identifier,'approved',crime_revision='other')
    reg.transition(identifier,'approved',crime_revision='r1')
    assert reg.entries()['active']
    reg.clear_selection();reg.rollback(identifier,crime_revision='r1')
    before=reg.path(identifier).read_bytes();reg.transition(identifier,'retired',crime_revision='r1')
    assert not reg.entries()['active'] and reg.path(identifier).read_bytes()==before
    with pytest.raises(ValueError):reg.rollback(identifier,crime_revision='r1')
    assert Registry.stale(reg.load(identifier),'changed')
    # Unused demographic changes do not stale count-only features.
    assert not Registry.stale(reg.load(identifier),'r1','different-demographic')


def test_extraction_pins_revisions_and_rejects_moving_marker(monkeypatch):
    import phase8.dataset as module
    calls=[]
    class Reader:
        def __init__(self,db):self.db=db
        def active(self):return {'revision':{'id':'r1' if not calls else 'r2'}}
        def observations(self,revision):calls.append(revision);return []
        def population(self,revision):assert revision=='r1';return []
        def categories(self):return []
        def jurisdictions(self):return []
        def sources(self,revision):assert revision=='r1';return []
    class DB:
        def run_query(self,*args,**kw):return [{'revision':{'id':'d1'}}]
    monkeypatch.setattr(module,'OfficialReader',Reader)
    with pytest.raises(ValueError,match='moved'):extract(DB())
    assert calls==['r1']


def test_retired_history_does_not_consume_active_forecast_read_budget(monkeypatch):
    import phase8.service as module
    class Reader:
        def __init__(self,db):pass
        def active(self):return {'revision':{'id':'r1'}}
        def jurisdictions(self):return [{'id':f'j{i}','canonicalName':f'j{i}'} for i in range(36)]
        def categories(self):return [{'id':'software-current','family':'total'}]
        def observations(self,**kw):return [{'categoryId':'software-current','referenceYear':2024,'sourceAuthority':'software-fixture','jurisdictionId':f'j{i}','availability':'available','value':i} for i in range(36)]
    class History:
        def entries(self):return {'models':{str(i):{'categoryId':'software-current','status':'retired'} for i in range(200)},'active':{}}
        def load(self,*a):pytest.fail('Retired artifacts must not be scanned on current reads')
    monkeypatch.setattr(module,'OfficialReader',Reader)
    assert module.ForecastService(None,History()).result()['availability']=='unavailable'
