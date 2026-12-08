import copy
import pytest
from recovery.assets import content_hash,verify_originals
from phase4.plan import build_plan,validate_plan,registry,identity,counts
from phase4.tests.fixtures import finalize,fixture_revision


def test_deterministic_plan_and_registry():
    plan=build_plan();assert plan==build_plan();assert plan['sourceHashes']==verify_originals()
    assert len(registry())==36 and sum(r['jurisdictionType']=='union-territory' for r in registry())==8
    assert counts(plan)['managedNodes']==438 and counts(plan)['managedRelationships']==1297
    assert not any(n['label']=='State' for n in plan['nodes'])


@pytest.mark.parametrize('value',[None,True,'320274',float('nan'),float('inf'),-1,320274.0])
def test_invalid_counts_and_missingness_rejected(value):
    plan=build_plan();o=next(n['properties'] for n in plan['nodes'] if n['label']=='CrimeObservation' and n['properties']['metricType']=='registered_cases');o['value']=value
    with pytest.raises(ValueError):validate_plan(finalize(plan))


@pytest.mark.parametrize('damage',['orphan','duplicate-edge','direction','missing-field','schema','checksum','logical-identity','cardinality','unit','string-type','list-type','publication-incomplete'])
def test_invalid_schema_plans_rejected(damage):
    plan=build_plan();o=next(n['properties'] for n in plan['nodes'] if n['label']=='CrimeObservation')
    if damage=='orphan':plan['relationships'][0]['target']='missing'
    elif damage=='duplicate-edge':plan['relationships'].append(copy.deepcopy(plan['relationships'][0]))
    elif damage=='direction':plan['relationships'][0]['source'],plan['relationships'][0]['target']=plan['relationships'][0]['target'],plan['relationships'][0]['source']
    elif damage=='missing-field':del o['sourceLocator']
    elif damage=='schema':plan['schemaVersion']=99
    elif damage=='checksum':plan['sourceHashes']['crime_model.pkl']='bad'
    elif damage=='logical-identity':o['logicalKey']='bad'
    elif damage=='cardinality':plan['relationships']=[r for r in plan['relationships'] if not(r['source']==o['id'] and r['type']=='DERIVED_FROM')]
    elif damage=='unit':o['unit']='victims'
    elif damage=='string-type':o['sourceLocator']=123
    elif damage=='list-type':o['qualityFlags']='verified'
    elif damage=='publication-incomplete':next(n['properties'] for n in plan['nodes'] if n['label']=='GraphSchema')['compatibilityLogicalKeys'].append('unavailable-metric')
    with pytest.raises(ValueError):validate_plan(finalize(plan))


def test_missing_population_is_not_zero_and_dates_unknown():
    plan=build_plan();pops=[n['properties'] for n in plan['nodes'] if n['label']=='PopulationObservation']
    missing=[o for o in pops if o['availability']=='unavailable']
    assert len(missing)==2 and all('value' not in o and 'boundaryId' not in o for o in missing)
    assert all('publicationDate' not in n['properties'] and 'url' not in n['properties'] for n in plan['nodes'] if n['label']=='SourceRelease')
    assert all('validFrom' not in n['properties'] for n in plan['nodes'] if n['label']=='BoundaryVersion')


def test_future_revision_and_additional_year_require_no_new_schema():
    plan,revision=fixture_revision(build_plan());validate_plan(plan)
    assert any(n['properties'].get('referenceYear')==2023 for n in plan['nodes'])
    assert not any('crime2023' in n['properties'] for n in plan['nodes'])
    candidate,_=fixture_revision(build_plan(),candidate=True);validate_plan(candidate)
