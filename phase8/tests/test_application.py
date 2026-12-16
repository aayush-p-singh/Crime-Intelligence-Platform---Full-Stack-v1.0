"""API/CIO contracts on real isolated Phase 5 evidence; never primary writes."""
import os
import uuid
from pathlib import Path

import pytest


@pytest.fixture(scope='module')
def forecast_app():
    from phase5.graph import ingest,cleanup_test
    from app import create_app
    from application_config import ApplicationConfig
    from phase3.tests.support import ISSUER,verifier
    path=Path(os.environ['CRIME_INTEL_TEMPORAL_TEST_CONFIG'])
    ingest(path,apply=True,publish=True)
    cfg=ApplicationConfig(environment='test',reader_mode='temporal',recovery_config_path=str(path),auth_url=ISSUER,auth_public_key='test-public-key',request_limit=100)
    app=create_app(cfg,auth_verifier=verifier(cfg),ai_provider=lambda _:pytest.fail('Forecast must never call external AI'))
    yield app
    app.extensions['database'].close();cleanup_test(path)


def test_current_forecast_unavailable_and_historical_separation(forecast_app):
    client=forecast_app.test_client();result=client.get('/api/forecasts/availability').json
    assert result['targetPeriod']==2025 and result['lastObservedYear']==2024
    assert result['availability']=='unavailable' and result['pointEstimate'] is None
    assert result['historicalCoverage'][-1]['value']==5885867
    assert result['historicalCoverage'][-1]['comparability']=='classification-transition'
    assert len(result['historicalCoverage'])==5
    assert client.get('/api/dashboard/kpis').json['totalCrime']==5885867
    assert '.recovery-local' not in str(result)


@pytest.mark.parametrize('query',['targetYear=2026','targetYear=nan','targetYear=2024','target=murder','scope=unknown','horizon=5'])
def test_unsupported_forecast_requests(forecast_app,query):
    assert forecast_app.test_client().get('/api/forecasts/availability?'+query).status_code==400


def test_forecast_api_scope_and_target_definitions(forecast_app):
    client=forecast_app.test_client()
    for target in ('women','cyber','ipc-bns','sll'):
        result=client.get('/api/forecasts/availability?target='+target+'&scope=delhi').json
        assert result['availability']=='unavailable' and result['pointEstimate'] is None
        assert result['geographicScope']=='delhi' and result['targetPeriod']==2025
    assert client.get('/api/forecasts/targets').json['automaticRetraining'] is False


def test_cio_forecasts_do_not_fabricate_or_bypass_auth(forecast_app):
    from phase3.tests.support import token
    client=forecast_app.test_client()
    data={'message':'Predict total crimes in delhi next year','conversationId':str(uuid.uuid4())}
    assert client.post('/api/officer',json=data).status_code==401
    response=client.post('/api/officer',json=data,headers={'Authorization':'Bearer '+token()})
    assert response.status_code==200
    assert response.json['intent']=='FORECAST_UNAVAILABLE'
    assert response.json['historicalContext']['forecast']['pointEstimate'] is None
    data['message']='Predict crimes in 2036'
    assert client.post('/api/officer',json=data,headers={'Authorization':'Bearer '+token()}).json['intent']=='FORECAST_UNAVAILABLE'


def test_database_failure_is_sanitized(forecast_app,monkeypatch):
    from api_errors import DatabaseUnavailable
    def fail(*a,**kw):raise DatabaseUnavailable()
    monkeypatch.setattr(forecast_app.extensions['database'],'run_query',fail)
    response=forecast_app.test_client().get('/api/forecasts/availability')
    assert response.status_code==503
    assert 'password' not in response.text and 'Traceback' not in response.text
