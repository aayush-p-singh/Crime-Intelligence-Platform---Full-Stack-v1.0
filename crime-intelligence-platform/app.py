"""Crime-Intel historical API. Optional providers never block descriptive analytics."""
import logging
import math
import uuid
from datetime import datetime, timezone
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from werkzeug.exceptions import HTTPException
from application_config import ApplicationConfig
from api_errors import APIError
from graph.neo4j_connection import Neo4jConnection
from services.analytics import AnalyticsService, SOURCE, LIMITATIONS
from services.legacy_model import LegacyModel
from services.crime_officer import CrimeOfficer
from services.threats.threat_intelligence_service import ThreatIntelligenceService
from phase4.reader import TemporalIntegrityError
from phase7.service import PopulationIntelligenceService
from phase8.service import ForecastService, TARGETS as FORECAST_TARGETS
from security import SupabaseVerifier, RequestLimiter

PROTECTED = {"officer_chat", "insight", "predict", "voice_transcribe", "voice_synthesize"}


def create_app(config=None, *, database=None, auth_verifier=None, ai_provider=None):
    config = config or ApplicationConfig.from_env()
    if config.environment != "test" and (auth_verifier is not None or ai_provider is not None or database is not None):
        raise ValueError("Injected verification/provider boundaries are restricted to isolated tests")
    application = Flask(__name__)
    application.config.update(MAX_CONTENT_LENGTH=8 * 1024 * 1024, JSON_SORT_KEYS=False)
    application.json.ensure_ascii = False
    CORS(application, origins=list(config.origins), allow_headers=["Content-Type", "Authorization"], supports_credentials=False)
    db = database or Neo4jConnection(config)
    analytics, model = AnalyticsService(db), LegacyModel()
    population = PopulationIntelligenceService(db)
    forecasts = ForecastService(db)
    threats = ThreatIntelligenceService(analytics, model)
    verifier = auth_verifier or SupabaseVerifier(config)
    officer = CrimeOfficer(analytics, provider=ai_provider, external_enabled=config.external_ai_enabled, population=population)
    officer.forecasts = forecasts
    limiter = RequestLimiter(config.request_limit)
    application.extensions.update(analytics=analytics, database=db, legacy_model=model, officer=officer, population=population, app_config=config)

    @application.before_request
    def authorize():
        g.request_id = uuid.uuid4().hex
        if request.method == "OPTIONS":
            return None
        if request.endpoint in PROTECTED:
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer ") or len(header.split()) != 2:
                raise APIError("AUTHENTICATION_REQUIRED", "Sign in to use this feature.", 401)
            g.user = verifier.verify(header[7:])
            limiter.check(g.user["id"])
        elif request.endpoint == "threat_forecast":
            limiter.check("forecast:" + (request.remote_addr or "unknown"))
        if config.reader_mode == 'legacy' and request.args.get('year') not in (None, '2022'):
            raise APIError('LEGACY_YEAR_SELECTION_UNAVAILABLE', 'Explicit legacy mode exposes the fixed 2022 snapshot; its history is separately labelled.', 409)

    @application.after_request
    def headers(response):
        response.headers["X-Crime-Intel-Reader"] = config.reader_mode
        response.headers["X-Request-ID"] = getattr(g, "request_id", "")
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.endpoint in PROTECTED:
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.errorhandler(APIError)
    def api_error(error):
        return jsonify({"error": {"code": error.code, "message": error.message}, "message": error.message, "requestId": getattr(g, "request_id", "")}), error.status

    @application.errorhandler(Exception)
    def unexpected(error):
        if isinstance(error, HTTPException):
            return api_error(APIError("INVALID_REQUEST", "Invalid request.", error.code or 400))
        logging.getLogger("crime_intel").error("request_failed type=%s request_id=%s", type(error).__name__, getattr(g, "request_id", ""))
        return api_error(APIError("INTERNAL_ERROR", "Application request failed.", 500))

    @application.errorhandler(TemporalIntegrityError)
    def temporal_integrity_error(error):
        return api_error(APIError("TEMPORAL_GRAPH_INVALID", "Accepted temporal evidence is incomplete or invalid.", 503))

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise APIError("INVALID_JSON", "A JSON object is required.")
        return data

    def prediction(state):
        try:
            return model.predict_state(state)
        except APIError as error:
            return {"risk": None, "riskLevel": None, "status": "unavailable", "limitation": error.message}

    def with_prediction(state):
        result = prediction(state)
        return {**state, "prediction": result, "risk": result["risk"], "riskClassificationKind": "legacy-experimental"}

    @application.get('/api/forecasts/availability')
    def forecast_availability():
        if set(request.args)-{'target','scope','targetYear'}:
            raise APIError('INVALID_FORECAST_REQUEST','Unsupported forecast query parameter.')
        text=request.args.get('targetYear')
        if text is not None and (len(text)!=4 or not text.isascii() or not text.isdigit()):
            raise APIError('INVALID_FORECAST_YEAR','Choose an integer target reporting year.')
        return jsonify(forecasts.result(request.args.get('target','total'),request.args.get('scope','national'),int(text) if text else None))

    @application.get('/api/forecasts/targets')
    def forecast_targets():
        return jsonify({'targets':FORECAST_TARGETS,'horizon':'next accepted annual reporting period only',
                        'automaticPromotion':False,'automaticRetraining':False})

    @application.get("/health/live")
    def live():
        return jsonify({"status": "alive"})

    @application.get("/health/ready")
    def ready():
        checks = {"database": False, "model": False, "assets": False}
        try:
            target = config.database_target()
            from recovery.assets import verify_originals
            from phase4.graph import verify_compatible
            verify_originals()
            checks["assets"] = True
            verify_compatible(config.recovery_config_path, reader_mode=config.reader_mode)
            analytics.national()
            checks["database"] = True
        except Exception:
            pass
        try:
            model.load()
            checks["model"] = True
        except APIError:
            pass
        return jsonify({"status": "ready" if all(checks.values()) else "not-ready", "checks": checks, "readerMode": config.reader_mode,
                        "historicalPeriod": str(analytics.national()["referenceYear"]) if checks["database"] and analytics.modern() else "2020–2022", "optionalExternalAI": "disabled" if not config.external_ai_enabled else "configured-not-live-verified"}), 200 if all(checks.values()) else 503

    @application.get('/api/data/metadata')
    def data_metadata():
        modern = analytics.modern()
        if modern:
            return jsonify(modern.metadata())
        from phase6.engine import status as cade_status
        return jsonify({'availableYears':[2020,2021,2022], 'latestAcceptedYear':2022, 'yearSelectionSupported':False,
                        'sourceVerification':'retained-repository-reconciled', 'publicationDate':None,
                        'limitations':LIMITATIONS, 'sources':[], 'synchronization':cade_status()})

    @application.get("/states")
    def states():
        return jsonify([s["name"] for s in analytics.states()])

    @application.get("/map-data")
    def map_data():
        return jsonify([with_prediction(s) for s in analytics.states()])

    @application.get("/state/<state_name>")
    @application.get("/api/state/<state_name>")
    def state_data(state_name):
        return jsonify(analytics.state(state_name))

    @application.get("/compare/<state1>/<state2>")
    def compare_states(state1, state2):
        return jsonify([with_prediction(s) for s in analytics.comparison(state1, state2)])

    @application.get("/api/dashboard/kpis")
    def dashboard_kpis():
        return jsonify(analytics.national())

    for suffix, metric in [("crime-rate", "crimeRate"), ("women-crime", "womenCrime"), ("chargesheet", "chargesheetRate"), ("total-crime", "totalCrime")]:
        application.add_url_rule("/api/dashboard/" + suffix, "dashboard_" + suffix, lambda metric=metric: jsonify(analytics.rankings(metric)))
        application.add_url_rule("/api/charts/" + suffix, "charts_" + suffix, lambda metric=metric: jsonify(analytics.rankings(metric, 36)))

    @application.get("/api/dashboard/trend")
    def dashboard_trend():
        return jsonify(analytics.national()["history"])

    @application.get("/api/dashboard/risk-distribution")
    @application.get("/api/charts/risk-distribution")
    def risk_distribution():
        classifications = [prediction(s)["risk"] for s in analytics.states() if s["referenceYear"] == 2022]
        return jsonify([{"name": label, "value": classifications.count(label), "classificationKind": "legacy-experimental"} for label in sorted(set(classifications))])

    @application.get("/api/predict/<state>")
    def predict_state(state):
        return jsonify(model.predict_state(analytics.state(state)))

    @application.post("/api/forecast")
    def threat_forecast():
        result = model.predict_features(body())
        return jsonify({**result, "forecasted_threat_level": result["risk"], "notice": "Compatibility field contains an experimental classification, not a future forecast."})

    @application.post("/predict")
    def predict():
        data = body().get("stateData")
        if not isinstance(data, dict) or not isinstance(data.get("name"), str):
            raise APIError("INVALID_STATE", "A historical jurisdiction name is required.")
        result = model.predict_state(analytics.state(data["name"]))
        return jsonify({**result, "Risk_Level": result["risk"], "Recommendation": result["limitation"]})

    @application.get("/api/graph/<state>")
    def graph_data(state):
        return jsonify(analytics.graph(state))

    def temporal():
        if config.reader_mode != "temporal":
            raise APIError("TEMPORAL_READER_NOT_SELECTED", "Select the validated temporal reader explicitly.", 409)
        return analytics.temporal_reader()

    def temporal_filters():
        if set(request.args) - {"year", "category", "metric", "revision"}:
            raise APIError("INVALID_QUERY", "Unsupported temporal query parameter.")
        try:
            return {"year": int(request.args["year"]) if "year" in request.args else None,
                    "category":request.args.get("category"),"metric":request.args.get("metric"),"revision":request.args.get("revision")}
        except (ValueError,TypeError):raise APIError("INVALID_YEAR", "Reference year must be an integer.") from None

    @application.get("/api/temporal/observations/<state>")
    def temporal_observations(state):
        reader=temporal()
        try:
            filters=temporal_filters()
            selected_revision=reader.revision(filters['revision'])
            filters['revision']=selected_revision
            rows=reader.observations(state,**filters)
            return jsonify({"observations":rows,"available":bool(rows),"readerMode":"temporal","revisionId":selected_revision,"sourceCertified":bool(rows) and all(o['sourceAuthority']=='government-source' for o in rows)})
        except ValueError:raise APIError("INVALID_TEMPORAL_QUERY", "Invalid jurisdiction, period, category, metric or revision.") from None

    @application.get("/api/temporal/population/<state>")
    def temporal_population(state):
        filters=temporal_filters()
        if filters["category"] or filters["metric"]:raise APIError("INVALID_QUERY", "Population queries accept year and revision only.")
        try:return jsonify({"observations":temporal().population(state,year=filters['year'],revision=filters['revision']),"readerMode":"temporal"})
        except ValueError:raise APIError("INVALID_TEMPORAL_QUERY", "Invalid population jurisdiction, year or revision.") from None

    @application.get("/api/temporal/periods")
    def temporal_periods():
        try:return jsonify({"years":temporal().periods(**temporal_filters()),"readerMode":"temporal"})
        except ValueError:raise APIError("INVALID_TEMPORAL_QUERY", "Invalid temporal filter.") from None

    @application.get("/api/temporal/lineage/<identifier>")
    def temporal_lineage(identifier):
        try:return jsonify(temporal().lineage(identifier))
        except ValueError:raise APIError("LINEAGE_NOT_FOUND", "Observation lineage unavailable.", 404) from None

    @application.get("/api/temporal/revisions")
    def temporal_revisions():
        return jsonify({"revisions":temporal().revisions(),"readerMode":"temporal"})

    @application.get("/api/temporal/trend/<state>")
    def temporal_trend(state):
        filters=temporal_filters()
        if filters['year'] is not None or filters['metric'] not in (None,'registered_cases'):raise APIError("INVALID_QUERY", "Trend uses registered counts across reporting years.")
        try:
            return jsonify({**temporal().trend(state,category=filters['category'] or 'ci:category:ipc-sll-total',revision=filters['revision']),'readerMode':'temporal'})
        except ValueError:raise APIError("INVALID_TEMPORAL_QUERY", "Invalid temporal trend filter.") from None

    def population_service():
        if config.reader_mode != "temporal":
            raise APIError("TEMPORAL_READER_NOT_SELECTED", "Select the validated temporal reader to access demographic projections.", 409)
        return population

    @application.get("/api/population/national")
    def population_national():
        if set(request.args) - {"source", "at"}:
            raise APIError("INVALID_QUERY", "Unsupported population query parameter.")
        return jsonify(population_service().national_estimate(source=request.args.get("source"), at=request.args.get("at")))

    @application.get("/api/population/jurisdictions")
    def population_jurisdictions():
        if set(request.args) - {"at"}:
            raise APIError("INVALID_QUERY", "Unsupported population query parameter.")
        return jsonify(population_service().all_jurisdictions_estimates(at=request.args.get("at")))

    @application.get("/api/population/jurisdiction/<state_name>")
    def population_jurisdiction(state_name):
        if set(request.args) - {"at"}:
            raise APIError("INVALID_QUERY", "Unsupported population query parameter.")
        return jsonify(population_service().jurisdiction_estimate(state_name, at=request.args.get("at")))

    @application.get("/api/population/series/<scope>")
    def population_series(scope):
        if set(request.args) - {"source", "fromYear", "toYear"}:
            raise APIError("INVALID_QUERY", "Unsupported population series query parameter.")
        try:
            from_year = int(request.args.get("fromYear", 2011))
            to_year = int(request.args.get("toYear", 2036))
        except (ValueError, TypeError):
            raise APIError("INVALID_YEAR_RANGE", "fromYear and toYear must be integers.") from None
        return jsonify(population_service().series(scope, source=request.args.get("source"), from_year=from_year, to_year=to_year))

    @application.get("/api/population/metadata")
    @application.get("/api/population/sources")
    def population_metadata():
        return jsonify(population_service().metadata())

    @application.get("/api/population/graph/<scope>")
    def population_graph(scope):
        if set(request.args) - {"source"}:
            raise APIError("INVALID_QUERY", "Unsupported population graph parameter.")
        return jsonify(population_service().graph_neighborhood(scope, series_id=request.args.get("source") or "mohfw-ncp-2020"))

    @application.get("/api/report")
    def report_data():
        names = request.args.get("states")
        return jsonify(analytics.report(names.split("|") if names else None))

    @application.post("/api/officer")
    def officer_chat():
        data = body()
        return jsonify(officer.chat_with_metadata(data.get("message"), user_id=g.user["id"], conversation_id=data.get("conversationId")))

    @application.get("/api/insight/<state>/<metric>")
    def insight(state, metric):
        if metric not in {"crimeRate", "womenCrime", "chargesheetRate", "totalCrime"}:
            raise APIError("INVALID_METRIC", "Unsupported historical insight metric.")
        record = analytics.state(state)
        value, year = record[metric], record['referenceYear']
        return jsonify({"insight": f"{state}, {year} {metric}: {value if value is not None else 'Data unavailable'}. {record['source']}.", "source": record['source'], "referenceYear": year})

    @application.get("/api/executive-briefing")
    def executive_briefing():
        modern = analytics.modern()
        if modern:
            summary, metadata = modern.national(), modern.metadata()
            year = summary['referenceYear']
            return jsonify({'executiveSummary':f"Annual {year} overview: {summary['totalCrime']:,} registered crimes; {summary['totalWomenCrime'] if summary['totalWomenCrime'] is not None else 'unavailable'} reported women-crime cases.",
                'majorNationalThreats':'Descriptive registration counts do not establish current threats.', 'majorInternationalThreats':'Unavailable.',
                'cybercrimeUpdates':f"{year}: {summary['totalCyberCrime'] if summary['totalCyberCrime'] is not None else 'Unavailable'} registered cybercrime cases.",
                'financialFraudUpdates':'Not independently ingested.', 'emergingCrimeTrends':metadata['limitations'][1],
                'recommendedActions':'Review sources, metric coverage and classification limitations.', 'riskLevel':'Unavailable', 'confidence':'Official additions; retained history separately qualified',
                'retrievalTimestamp':datetime.now(timezone.utc).isoformat(), 'retrievalRequired':False,'retrievalSucceeded':False,
                'sources':[{'title':r['title'],'url':r['url'],'publicationDate':None,'sourceName':r.get('publisher')} for r in metadata['sources'] if r.get('url')],
                'status':'historical','partial':False,'referencePeriod':str(year),'source':summary['source'],
                'notice':'Annual accepted database evidence; no live retrieval or AI synthesis.','limitations':metadata['limitations']})
        summary = analytics.national()
        display = lambda value: f"{value:,}" if value is not None else "Data unavailable"
        return jsonify({"executiveSummary": f"Historical 2022 overview: {display(summary['totalCrime'])} registered crimes and {display(summary['totalWomenCrime'])} reported crimes against women across 36 jurisdictions.",
            "majorNationalThreats": "Historical descriptive statistics do not establish current threats.", "majorInternationalThreats": "Data unavailable.",
            "cybercrimeUpdates": "Category not present in historical dataset.", "financialFraudUpdates": "Category not present in historical dataset.",
            "emergingCrimeTrends": "Historical totals are available for 2020–2022 only.", "recommendedActions": "Review source coverage and limitations before interpretation.",
            "riskLevel": "Unavailable", "confidence": "Not independently source-certified", "retrievalTimestamp": datetime.now(timezone.utc).isoformat(),
            "retrievalRequired": False, "retrievalSucceeded": False, "sources": [], "status": "historical", "partial": False,
            "referencePeriod": "2020–2022", "source": SOURCE, "notice": "Historical database briefing; no live news or AI synthesis.", "limitations": LIMITATIONS})

    @application.get("/api/threat-intelligence")
    def threat_overview():
        return jsonify(threats.get_overview())

    @application.get("/api/threat-intelligence/<state>")
    def threat_state(state):
        return jsonify(threats.get_state(state))

    @application.post("/api/voice/transcribe")
    def voice_transcribe():
        if not config.external_ai_enabled:
            raise APIError("VOICE_UNAVAILABLE", "Optional voice provider is disabled.", 503)
        from services.voice import transcribe
        return jsonify(transcribe(request.files.get("audio")))

    @application.post("/api/voice/synthesize")
    def voice_synthesize():
        if not config.external_ai_enabled:
            raise APIError("VOICE_UNAVAILABLE", "Optional voice provider is disabled.", 503)
        from services.voice import synthesize
        from flask import Response
        return Response(synthesize(body().get("text")), mimetype="audio/wav")

    return application


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
