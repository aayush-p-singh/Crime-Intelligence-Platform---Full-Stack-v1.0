import uuid
import pytest
from api_errors import APIError
from phase3.tests.support import token, TEST_USER, OTHER_USER

PUBLIC = ["/health/live", "/states", "/map-data", "/api/dashboard/kpis", "/api/dashboard/trend",
          "/api/dashboard/crime-rate", "/api/charts/women-crime", "/api/state/delhi", "/state/delhi",
          "/compare/delhi/bihar", "/api/predict/delhi", "/api/graph/delhi", "/api/report", "/api/executive-briefing",
          "/api/threat-intelligence/delhi"]


@pytest.mark.parametrize("path", PUBLIC)
def test_public_contracts(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert r.is_json and "X-Request-ID" in r.headers


def test_map_contract_no_fabrication(client):
    rows = client.get("/map-data").json
    assert len(rows) == 36
    delhi = next(r for r in rows if r["name"] == "delhi")
    assert delhi["crimeRate"] == 1518.2 and delhi["womenCrime"] == 14247 and delhi["totalCrime"] == 320274
    assert delhi["referenceYear"] == 2022 and delhi["prediction"]["classificationKind"] == "legacy-experimental"
    threat = client.get("/api/threat-intelligence/delhi").json
    assert threat["threatScore"] is None and all(v is None for v in threat["categoryScores"].values())


def test_reports_same_authority_and_failure(client, database):
    for query, names in [("", 36), ("?states=delhi", 1), ("?states=delhi%7Cbihar", 2)]:
        report = client.get("/api/report" + query).json
        assert len(report["states"]) == names
        assert report["metrics"]["totalCrime"] == sum(s["totalCrime"] for s in report["states"])
        assert report["sourceUrls"] == []
    database.available = False
    assert client.get("/api/report").status_code == 503
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503


@pytest.mark.parametrize("path,method", [("/api/officer", "post"), ("/api/voice/synthesize", "post"),
                                        ("/api/voice/transcribe", "post"), ("/predict", "post"), ("/api/insight/delhi/crimeRate", "get")])
def test_authentication_required(client, path, method):
    assert getattr(client, method)(path).status_code == 401


def ask(client, message, *, conversation=None, jwt=None):
    return client.post("/api/officer", headers={"Authorization": "Bearer " + (jwt or token())},
                       json={"message": message, "conversationId": conversation or str(uuid.uuid4())})


def test_cio_historical_years_and_national(client):
    result = ask(client, "National total registered crimes in 2020 2021 2022")
    assert result.status_code == 200
    assert all(number in result.json["reply"] for number in ("6,601,285", "6,096,310", "5,824,946"))
    assert result.json["evidence"]["sourceUrls"] == []
    assert "not independently" in result.json["reply"].lower()


def test_cio_followups_and_user_isolation(client):
    conversation = str(uuid.uuid4())
    assert "Delhi" in ask(client, "Total crimes in Delhi in 2022", conversation=conversation).json["reply"]
    assert "266,070" in ask(client, "And 2020?", conversation=conversation).json["reply"]
    other = ask(client, "And 2020?", conversation=conversation, jwt=token(OTHER_USER)).json
    assert other["intent"] == "NATIONAL_DATA" and "6,601,285" in other["reply"]


def test_cio_comparison_missing_current_and_categories(client):
    comparison = ask(client, "Compare Delhi and Bihar total crime 2022").json
    assert [s["name"] for s in comparison["historicalContext"]["states"]] == ["delhi", "bihar"]
    assert "unavailable" in ask(client, "2011 population in Telangana").json["reply"].lower()
    current = ask(client, "Latest crimes today in Delhi").json
    assert current["intent"] == "LIVE_INTELLIGENCE" and current["retrieval"]["succeeded"] is False
    assert "not present" in ask(client, "Cybercrime in Kerala 2022").json["reply"]


def test_unavailable_national_values_and_unsupported_women_rate(client, database):
    database.rows[0]["womenCrime"] = None
    assert "Data unavailable" in client.get("/api/executive-briefing").json["executiveSummary"]
    assert "unavailable" in ask(client, "National women crime counts 2022").json["reply"]
    assert "denominator" in ask(client, "Delhi crimes against women rate 2022").json["reply"]


def test_cio_history_order_bounds(client, application):
    conversation = str(uuid.uuid4())
    for _ in range(12): assert ask(client, "Delhi total crimes 2022", conversation=conversation).status_code == 200
    history = application.extensions["officer"].store.session(TEST_USER, conversation)["history"]
    assert len(history) == 20
    assert [m["role"] for m in history] == ["user", "assistant"] * 10


def test_cio_provider_failure_is_not_fake_success(config, database):
    from app import create_app
    from dataclasses import replace
    from phase3.tests.support import verifier
    def fail(_): raise APIError("AI_UNAVAILABLE", "Optional model unavailable.", 503)
    app = create_app(replace(config, external_ai_enabled=True), database=database, auth_verifier=verifier(config), ai_provider=fail)
    r = ask(app.test_client(), "Explain Delhi total crime 2022")
    assert r.status_code == 503 and r.json["error"]["code"] == "AI_UNAVAILABLE"


def test_errors_are_sanitized_and_cors_restricted(client, database):
    assert client.get("/api/state/not-real").status_code == 404
    assert client.post("/api/forecast", json={}).status_code == 400
    database.available = False
    r = client.get("/states")
    assert r.status_code == 503 and "Traceback" not in r.text and "password" not in r.text
    r = client.get("/health/live", headers={"Origin": "https://untrusted.invalid"})
    assert "Access-Control-Allow-Origin" not in r.headers
    r = client.options("/api/officer", headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST"})
    assert r.headers["Access-Control-Allow-Origin"] == "http://127.0.0.1:5173"
