import copy
import json
import pytest
from recovery.assets import ROOT
from phase5.extraction import extract,validate_rate_denominators
from phase5.plan import build_plan
from phase6.adapter import observations
from phase6.registry import load


def test_rate_rounding_interval_not_point_equality():
    table={'rows':[{'values':[1,2,100,1.0,100.1,50.0]}]}
    assert validate_rate_denominators(table) is table


def test_incompatible_published_denominator_quarantined():
    with pytest.raises(ValueError):validate_rate_denominators({'rows':[{'values':[1,2,100,1.0,300.0,50.0]}]})
    with pytest.raises(ValueError):validate_rate_denominators({'rows':[{'values':[1,2,100,None,100.0,50.0]}]})


def test_unavailable_rate_and_denominator_are_not_zero():
    table={'rows':[{'values':[1,2,100,None,None,50.0]}]}
    validate_rate_denominators(table)
    assert table['rows'][0]['values'][-3:-1]==[None,None]


def test_projected_missing_population_does_not_inherit_old_denominator():
    data=extract(persist=False)
    for family in ('total','women'):
        data[family]['rows'][0]['values'][-3:-1]=[None,None]
    entries=json.loads((ROOT/'phase5/manifests/acquisition.json').read_text())
    updates,_=observations(build_plan(),data,entries,load())
    jid=data['total']['rows'][0]['jurisdictionId']
    population=next(n['properties'] for n in updates if n['label']=='PopulationObservation' and n['properties']['jurisdictionId']==jid)
    assert population['availability']=='unavailable' and 'value' not in population and 'originalValue' not in population
    women=[n['properties'] for n in updates if n['properties']['jurisdictionId']==jid and 'denominatorReferenceYear' in n['properties']]
    assert women and all('denominatorOriginalValue' not in p for p in women)
