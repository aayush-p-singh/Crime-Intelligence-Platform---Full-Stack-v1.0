import copy
import math
import pytest
from api_errors import APIError
from application_config import ApplicationConfig
from graph.neo4j_connection import Neo4jConnection
from services.analytics import AnalyticsService, compatible_rate, growth
from services.legacy_model import LegacyModel, FEATURES


def test_national_reconciliation(analytics):
    result = analytics.national()
    assert [r["value"] for r in result["history"]] == [6601285, 6096310, 5824946]
    assert result["combinedHistoricalCrime"] == 18522541
    assert result["totalWomenCrime"] == 445256
    assert result["coverage"]["complete"] and result["coverage"]["jurisdictions"] == 36
    assert result["averageCrimeRate"] is None and result["averageChargesheetRate"] is None
    assert result["derivedCrimeRate"] == 5824946 / result["population2022Persons"] * 100000


def test_partial_aggregate_does_not_silently_fill(analytics):
    rows = analytics.states()[:2]
    rows[0]["womenCrime"] = None
    result = analytics.aggregate(rows)
    assert result["totalWomenCrime"] is None
    assert result["coverage"]["available"]["womenCrime"] == 1
    assert not result["coverage"]["complete"]


def test_lookup_and_comparison_order(analytics):
    assert analytics.state("NCT of Delhi")["totalCrime"] == 320274
    assert [s["name"] for s in analytics.comparison("Delhi", "Bihar")] == ["delhi", "bihar"]
    with pytest.raises(APIError): analytics.comparison("Delhi", "Delhi")
    with pytest.raises(APIError): analytics.state("invalid")


@pytest.mark.parametrize("state", ["telangana", "ladakh", "andhra pradesh", "jammu & kashmir"])
def test_population_boundaries(analytics, state):
    row = analytics.state(state)
    assert row["crimePer100k"] is None
    if state in {"telangana", "ladakh"}: assert row["population2011"] is None
    else: assert row["boundaryCompatible2011"] is False
    assert row["population2022Persons"] == round(row["population2022"] * 100000)
    assert row["population2022Unit"] == "lakh"


def test_rate_and_growth_definitions():
    assert compatible_rate(100, 100000, crime_year=2022, population_year=2022, boundary_compatible=True) == 100
    for denominator in (None, 0):
        assert compatible_rate(100, denominator, crime_year=2022, population_year=2022, boundary_compatible=True) is None
    assert compatible_rate(100, 100000, crime_year=2022, population_year=2011, boundary_compatible=True) is None
    assert compatible_rate(100, 100000, crime_year=2022, population_year=2022, boundary_compatible=False) is None
    assert growth(120, 100) == 20 and growth(100, 0) is None and growth(None, 10) is None


def test_graph_is_persisted_state_only(analytics):
    graph = analytics.graph("Delhi")
    assert len(graph["nodes"]) == 1 and graph["links"] == []
    assert graph["persistedRelationshipCount"] == 0


def test_model_known_vectors_and_probability(analytics):
    model = LegacyModel()
    for name, expected in [("andhra pradesh", "High"), ("delhi", "High"), ("nagaland", "Low")]:
        result = model.predict_state(analytics.state(name))
        assert result["risk"] == expected
        assert result["classificationKind"] == "legacy-experimental"
        assert abs(sum(result["modelProbabilities"].values()) - 1) < 1e-9
        assert result["predictedTotalCrime"] is None and result["riskScore"] is None


@pytest.mark.parametrize("value", [None, True, float("nan"), float("inf"), -1, "12"])
def test_model_rejects_invalid_features(value):
    data = dict(zip(FEATURES, [368.2, 25503, 88.9])); data[FEATURES[0]] = value
    with pytest.raises(APIError): LegacyModel().predict_features(data)


def test_model_rejects_bad_year_and_units():
    for extra in ({"referenceYear": 2021}, {"Women_Crimes_2022": 1.5}, {"Chargesheet_Rate_2022": 101}):
        with pytest.raises(APIError): LegacyModel().predict_features({**dict(zip(FEATURES, [368.2, 25503, 88.9])), **extra})


def test_read_only_query_allowlist():
    with pytest.raises(APIError, match="Unsupported analytical query"):
        Neo4jConnection().run_query("CREATE (:Unwanted)")


def test_database_configuration_boundaries(monkeypatch):
    monkeypatch.delenv("CIP_RECOVERY_CONFIG", raising=False)
    monkeypatch.setenv("NEO4J_URI", "neo4j+s://historical-unintended.invalid")
    with pytest.raises(ValueError): ApplicationConfig.from_env().database_target()
    with pytest.raises(ValueError): ApplicationConfig(environment="production").database_target()
    with pytest.raises(ValueError): ApplicationConfig(environment="development", recovery_config_path=".recovery-local/test.local.json").database_target()
