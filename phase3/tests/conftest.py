import copy
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "crime-intelligence-platform"))
from application_config import ApplicationConfig
from app import create_app
from services.analytics import AnalyticsService
from recovery.data import build_bundle
from phase3.tests.support import ISSUER, verifier


class FakeDatabase:
    def __init__(self, rows):
        self.rows, self.available = rows, True

    def run_query(self, query, **params):
        from graph.neo4j_connection import STATES_QUERY, RELATIONSHIPS_QUERY
        from api_errors import DatabaseUnavailable
        if not self.available:
            raise DatabaseUnavailable()
        if query == STATES_QUERY:
            return [{"state": r} for r in self.rows]
        if query == RELATIONSHIPS_QUERY:
            return [{"count": 0}]
        raise AssertionError("Unexpected query")


@pytest.fixture(scope="session")
def source_records():
    return build_bundle()[0]["records"]


@pytest.fixture
def database(source_records):
    return FakeDatabase(copy.deepcopy(source_records))


@pytest.fixture
def analytics(database):
    return AnalyticsService(database)


@pytest.fixture
def config():
    return ApplicationConfig(environment="test", recovery_config_path=str(ROOT / ".recovery-local/test.local.json"),
                             auth_url=ISSUER, auth_public_key="test-public-key", request_limit=100)


@pytest.fixture
def application(config, database):
    return create_app(config, database=database, auth_verifier=verifier(config))


@pytest.fixture
def client(application):
    return application.test_client()
