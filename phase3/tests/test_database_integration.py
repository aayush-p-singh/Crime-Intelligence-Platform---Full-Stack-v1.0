import os
from pathlib import Path
import pytest
from app import create_app
from application_config import ApplicationConfig
from recovery.assets import ARTIFACTS, ROOT
from recovery.graph import read_config, verify_database


@pytest.fixture
def real_app():
    path = os.getenv("CRIME_INTEL_RECOVERY_TEST_CONFIG")
    if not path: pytest.skip("Explicit isolated database config required")
    config = read_config(path)
    if config["role"] != "test": pytest.fail("Application integration tests require the test role")
    app = create_app(ApplicationConfig(environment="test", recovery_config_path=path))
    yield app
    app.extensions["database"].close()


def test_real_database_and_reader_compatibility(real_app):
    c = real_app.test_client()
    assert c.get("/health/ready").status_code == 200
    stats = c.get("/api/dashboard/kpis").json
    assert stats["totalCrime"] == 5824946 and stats["combinedHistoricalCrime"] == 18522541
    row = real_app.extensions["database"].get_state_data("Delhi")
    assert row["totalCrime"] == 320274 and row["womenCrime"] == 14247
    assert c.get("/api/graph/delhi").json["links"] == []


def test_database_outage_and_recovery(real_app):
    from recovery.local_neo4j import stop, start
    c = real_app.test_client()
    assert c.get("/health/ready").status_code == 200
    stop("test")
    try:
        assert c.get("/health/live").status_code == 200
        assert c.get("/health/ready").status_code == 503
        response = c.get("/map-data")
        assert response.status_code == 503 and response.json["error"]["code"] == "DATABASE_UNAVAILABLE"
    finally:
        start("test")
    assert c.get("/health/ready").status_code == 200
    assert len(c.get("/states").json) == 36
