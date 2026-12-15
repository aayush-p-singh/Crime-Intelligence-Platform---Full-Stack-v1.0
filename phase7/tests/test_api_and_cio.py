"""Tests for Phase 7 Population Intelligence API, historical denominator integrity, and CIO."""
import os
from pathlib import Path

import pytest

from phase7.graph import cleanup_test, ingest
from phase7.plan import build_demographic_plan


@pytest.fixture(scope="module")
def pop_app():
    path = Path(os.environ["CRIME_INTEL_TEMPORAL_TEST_CONFIG"])
    from phase5.graph import cleanup_test as cleanup_p5, ingest as ingest_p5, verify as verify_p5
    added_p5 = False
    try:
        verify_p5(path)
    except Exception:
        ingest_p5(path, apply=True, publish=True)
        added_p5 = True
    ingest(path, apply=True, publish=True, plan=build_demographic_plan())

    from app import create_app
    from application_config import ApplicationConfig
    from phase3.tests.support import ISSUER, verifier

    cfg = ApplicationConfig(
        environment="test",
        reader_mode="temporal",
        recovery_config_path=str(path),
        auth_url=ISSUER,
        auth_public_key="test-public-key",
        request_limit=100,
    )
    app = create_app(cfg, auth_verifier=verifier(cfg))
    yield app
    app.extensions["database"].close()
    cleanup_test(path)
    if added_p5:
        cleanup_p5(path)


def test_population_endpoints_and_coverage_qualifications(pop_app):
    client = pop_app.test_client()

    nat = client.get("/api/population/national?at=2026-12-15T23:41:56%2B05:30")
    assert nat.status_code == 200
    data = nat.json
    assert data["jurisdictionName"] == "india"
    assert data["seriesId"] == "un-wpp-2024-medium"
    assert data["estimatedPopulationRounded"] == 1482396704
    assert data["isLiveMeasurement"] is False and data["isProjectionEstimate"] is True
    assert data["comparisonSeries"]["seriesId"] == "mohfw-ncp-2020"
    assert data["comparisonSeries"]["estimatedPopulationRounded"] == 1434279288

    mohfw_nat = client.get("/api/population/national?source=mohfw-ncp-2020&at=2026-12-15T23:41:56%2B05:30")
    assert mohfw_nat.status_code == 200 and mohfw_nat.json["estimatedPopulationRounded"] == 1434279288

    # Invalid / out-of-coverage timestamps rejected
    assert client.get("/api/population/national?at=not-a-date").status_code == 400
    assert client.get("/api/population/national?at=2026-12-15T12:00:00").status_code == 400
    assert client.get("/api/population/national?at=2050-01-01T00:00:00%2B00:00").status_code == 422

    # 36 jurisdictions and honest coverage badges
    all_j = client.get("/api/population/jurisdictions?at=2026-12-15T23:41:56%2B05:30")
    assert all_j.status_code == 200 and all_j.json["count"] == 36

    ne = client.get("/api/population/jurisdiction/arunachal%20pradesh").json
    assert ne["coverageQualification"] == "grouped-cohort-prorated"

    ut = client.get("/api/population/jurisdiction/dadra%20%26%20nagar%20haveli%20and%20daman%20%26%20diu").json
    assert ut["coverageQualification"] == "boundary-mapped-merged-ut"
    assert any(d["year"] == 2023 and d["classification"] == "derived-compatible-2023-denominator" for d in ut["historicalDenominators"])

    tn_neg = client.get("/api/population/jurisdiction/tamil%20nadu?at=2033-07-01T00:00:00%2B05:30").json
    assert tn_neg["netChangePerDay"] < 0

    series = client.get("/api/population/series/national").json
    assert series["historicalAnchors"] and series["futureProjections"]

    meta = client.get("/api/population/metadata").json
    assert meta["jurisdictionCoverageSummary"]["totalJurisdictions"] == 36
    assert meta["primaryNationalSeries"] == "un-wpp-2024-medium"
    assert meta["primarySubnationalSeries"] == "mohfw-ncp-2020"
    assert len(meta["models"]) == 2

    graph = client.get("/api/population/graph/delhi").json
    assert any(n["group"] == "ProjectionModel" for n in graph["nodes"])
    assert any(e["type"] == "PROJECTED_USING" for e in graph["links"])


def test_historical_crime_denominators_unchanged(pop_app):
    client = pop_app.test_client()
    assert client.get("/api/dashboard/kpis?year=2024").json["totalCrime"] == 5885867
    assert client.get("/api/dashboard/kpis?year=2023").json["derivedCrimeRate"] is None
    assert client.get("/api/dashboard/kpis?year=2022").json["totalCrime"] == 5824946


def test_cio_distinguishes_census_current_estimate_future_and_unsupported(pop_app):
    from phase3.tests.support import token
    client = pop_app.test_client()
    headers = {"Authorization": "Bearer " + token()}
    cid = "04d4d5a1-a56c-422c-a21b-1b561099e375"

    r_cur = client.post("/api/officer", json={"message": "What is the current estimated population of India?", "conversationId": cid}, headers=headers)
    reply_low = r_cur.json["reply"].lower()
    assert r_cur.status_code == 200 and "world population prospects" in reply_low and "mohfw" in reply_low
    assert "methodology:" in reply_low and "estimated-current-population" in reply_low

    r_mohfw = client.post("/api/officer", json={"message": "What is India current MoHFW estimated population?", "conversationId": cid}, headers=headers)
    assert r_mohfw.status_code == 200 and "mohfw" in r_mohfw.json["reply"].lower()

    r_fut = client.post("/api/officer", json={"message": "What is the projected population of Delhi in 2031?", "conversationId": cid}, headers=headers)
    assert r_fut.status_code == 200 and "2031-07-01" in r_fut.json["reply"]

    r_cen = client.post("/api/officer", json={"message": "What was Delhi census population in 2011?", "conversationId": cid}, headers=headers)
    assert r_cen.status_code == 200 and "16,787,941" in r_cen.json["reply"]

    r_births = client.post("/api/officer", json={"message": "How many live births occurred today?", "conversationId": cid}, headers=headers)
    assert r_births.status_code == 200 and "unavailable" in r_births.json["reply"].lower()

    r_far = client.post("/api/officer", json={"message": "What is the projected population of India in 2050?", "conversationId": cid}, headers=headers)
    assert r_far.status_code == 200 and "unavailable" in r_far.json["reply"].lower()
