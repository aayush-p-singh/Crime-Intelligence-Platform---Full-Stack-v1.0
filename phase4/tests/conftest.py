import os
import sys
from pathlib import Path
import pytest
from recovery.assets import ROOT
from recovery.graph import read_config,connect
from phase4.graph import migrate

sys.path.insert(0,str(ROOT/'crime-intelligence-platform'))


@pytest.fixture(scope='session')
def temporal_path():
    path=os.getenv('CRIME_INTEL_TEMPORAL_TEST_CONFIG')
    if not path:pytest.skip('Explicit isolated temporal-test configuration required')
    config=read_config(path)
    if config['role']!='temporal-test':pytest.fail('Phase 4 tests require temporal-test, never primary/staging')
    migrate(path,apply=True)
    return Path(path)


@pytest.fixture
def temporal_db(temporal_path):
    from application_config import ApplicationConfig
    from graph.neo4j_connection import Neo4jConnection
    db=Neo4jConnection(ApplicationConfig(environment='test',reader_mode='temporal',recovery_config_path=str(temporal_path)))
    yield db
    db.close()


@pytest.fixture
def temporal_app(temporal_path):
    from app import create_app
    from application_config import ApplicationConfig
    from phase3.tests.support import ISSUER,verifier
    config=ApplicationConfig(environment='test',reader_mode='temporal',recovery_config_path=str(temporal_path),auth_url=ISSUER,auth_public_key='test-public-key',request_limit=100)
    app=create_app(config,auth_verifier=verifier(config))
    yield app
    app.extensions['database'].close()
