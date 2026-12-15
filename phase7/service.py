"""Read-only Population Intelligence analytical service backed by Neo4j demographic graph."""
import json
import threading
from datetime import datetime, timezone

from api_errors import APIError
from phase4.plan import registry as jurisdiction_registry
from phase4.reader import TemporalIntegrityError
from phase7 import queries as q7
from phase7.model import OutOfCoverageError, estimate_population, parse_timestamp
from phase7.schema import DEMOGRAPHIC_COUNTRY_ID, DEMOGRAPHIC_SCHEMA_ID, OWNER_P7
from recovery.data import EXPECTED_NAMES, normalize

PAGE_SIZE = 256
MAX_DEMOGRAPHIC_OBS = 100000
MAX_ESTIMATE_DAYS = 10000

SERIES_LIMITATIONS = [
    "Displayed live population figures are deterministic piecewise-linear evaluations of official projection models, not real-time birth/death or Census measurements.",
    "UN DESA World Population Prospects 2024 (Medium Variant) is the default national India series (incorporating 2011-2023 fertility/mortality updates and international migration); MoHFW Technical Group (July 2020) is canonical for all 36 State/UT projections and is preserved separately as the nationally consistent GoI comparison series without averaging.",
    "For the 7 North-Eastern States excluding Assam, the official MoHFW report derives state series by constant Census 2011 pro-rata shares from the combined North-East Cohort Component projection.",
    "Dadra & Nagar Haveli and Daman & Diu combines the two pre-merger MoHFW UT columns using exact matching dates and units.",
    "Historical crime rates (2020-2024) continue using their compatible reference-year denominators and are never recalculated with current 2026 population estimates.",
]


class PopulationIntelligenceService:
    def __init__(self, database):
        self.database = database
        self._lock = threading.RLock()
        self._cached_revision = None
        self._snapshot = None

    def _run(self, query, **params):
        return self.database.run_query(query, owner=OWNER_P7, **params)

    def _active(self):
        rows = self._run(q7.DEMOGRAPHIC_ACTIVE, schemaId=DEMOGRAPHIC_SCHEMA_ID)
        if len(rows) != 1:
            raise APIError("DEMOGRAPHIC_UNAVAILABLE", "Accepted demographic projection snapshot is unavailable.", 503)
        schema = rows[0]["schema"]
        revision = rows[0]["revision"]
        if schema.get("activeRevisionId") != revision.get("id"):
            raise TemporalIntegrityError("Demographic schema pointer mismatch")
        return schema, revision

    def _load_snapshot(self):
        schema, revision = self._active()
        rev_id = revision["id"]
        with self._lock:
            if self._snapshot is not None and self._cached_revision == rev_id:
                return self._snapshot

        models = [r["model"] for r in self._run(q7.DEMOGRAPHIC_MODELS, revisionId=rev_id, limit=50)]
        sources = [r["source"] for r in self._run(q7.DEMOGRAPHIC_SOURCES, revisionId=rev_id, limit=50)]
        boundaries = [r["boundary"] for r in self._run(q7.DEMOGRAPHIC_BOUNDARIES, limit=500)]
        revisions = [r["revision"] for r in self._run(q7.DEMOGRAPHIC_REVISIONS, limit=100)]

        observations = []
        after = ""
        while True:
            rows = self._run(
                q7.DEMOGRAPHIC_OBSERVATIONS_PAGE,
                revisionId=rev_id,
                after=after,
                jurisdictionId=None,
                seriesId=None,
                limit=PAGE_SIZE,
            )
            for row in rows:
                obs = row["observation"]
                if obs["id"] <= after or obs["revisionId"] != rev_id:
                    raise TemporalIntegrityError("Unstable demographic observation page")
                after = obs["id"]
                observations.append(obs)
                if len(observations) > MAX_DEMOGRAPHIC_OBS:
                    raise TemporalIntegrityError("Demographic observation budget exceeded")
            if len(rows) < PAGE_SIZE:
                cnt = self._run(q7.DEMOGRAPHIC_OBSERVATIONS_COUNT, revisionId=rev_id, jurisdictionId=None, seriesId=None)
                if len(cnt) != 1 or cnt[0]["count"] != len(observations):
                    raise TemporalIntegrityError("Demographic observation coverage count mismatch")
                break

        by_scope_series = {}
        for obs in observations:
            by_scope_series.setdefault((obs["jurisdictionId"], obs["seriesId"]), []).append(obs)
        for pts in by_scope_series.values():
            pts.sort(key=lambda o: o["referenceDate"])

        jurisdictions = jurisdiction_registry()
        by_name = {j["canonicalName"]: j for j in jurisdictions}
        by_jid = {j["id"]: j for j in jurisdictions}
        snap = {
            "schema": schema,
            "revision": revision,
            "revisions": revisions,
            "models": {m["seriesId"]: m for m in models},
            "sources": {s["artifact"]: s for s in sources},
            "sourcesList": sources,
            "boundaries": {b["id"]: b for b in boundaries},
            "byScopeSeries": by_scope_series,
            "jurisdictions": jurisdictions,
            "byName": by_name,
            "byJid": by_jid,
        }
        with self._lock:
            self._cached_revision = rev_id
            self._snapshot = snap
        return snap

    def _resolve_scope(self, snap, scope):
        if scope is None or str(scope).strip().lower() in ("india", "national", "in", "all"):
            return DEMOGRAPHIC_COUNTRY_ID, "india", "country"
        canonical = normalize(scope)
        if canonical not in snap["byName"]:
            raise APIError("STATE_NOT_FOUND", "Jurisdiction not found in demographic coverage.", 404)
        j = snap["byName"][canonical]
        return j["id"], j["canonicalName"], j["jurisdictionType"]

    def _resolve_source(self, snap, source=None, *, scope_id=DEMOGRAPHIC_COUNTRY_ID):
        default_id = "un-wpp-2024-medium" if scope_id == DEMOGRAPHIC_COUNTRY_ID else "mohfw-ncp-2020"
        if default_id not in snap["models"]:
            default_id = "mohfw-ncp-2020"
        series_id = source or default_id
        if series_id not in snap["models"]:
            raise APIError("INVALID_DEMOGRAPHIC_SOURCE", "Requested demographic projection series is unsupported.", 400)
        return series_id

    def _parse_at(self, at):
        if at is None:
            return None
        try:
            return parse_timestamp(at).isoformat()
        except ValueError:
            raise APIError("INVALID_TIMESTAMP", "Timestamp must be an ISO-8601 date-time with explicit timezone offset.", 400) from None

    def _build_estimate_payload(self, snap, jid, name, jtype, series_id, at_iso):
        points = snap["byScopeSeries"].get((jid, series_id))
        if not points:
            raise APIError("DEMOGRAPHIC_COVERAGE_UNAVAILABLE", "No projection series available for this jurisdiction and source.", 404)
        model = snap["models"][series_id]
        src_artifact = points[0]["sourceArtifacts"][0]
        src = snap["sources"].get(src_artifact, {})
        pub_date = src.get("publicationDate")
        cutoff = f"{pub_date}T00:00:00+00:00" if isinstance(pub_date, str) and len(pub_date) == 10 else pub_date
        try:
            est = estimate_population(points, at=at_iso, projection_cutoff=cutoff)
        except OutOfCoverageError as err:
            raise APIError("OUT_OF_PROJECTION_COVERAGE", str(err), 422) from None
        qual = points[0]["coverageQualification"]
        qual_desc = points[0]["coverageDescription"]
        return {
            "jurisdictionId": jid,
            "jurisdictionName": name,
            "jurisdictionType": jtype,
            "seriesId": series_id,
            "sourceSeries": model["sourceSeries"],
            "sourceEdition": model["sourceEdition"],
            "projectionVariant": model["projectionVariant"],
            "modelId": model["id"],
            "modelName": model["modelName"],
            "interpolationMethod": model["interpolationMethod"],
            "methodology": model["methodology"],
            "coverageQualification": qual,
            "coverageDescription": qual_desc,
            "dataAvailable": True,
            "unit": "persons",
            "acceptedDemographicRevisionId": snap["revision"]["id"],
            "provenance": {
                "title": src.get("title"),
                "publisher": src.get("publisher"),
                "edition": src.get("edition"),
                "url": src.get("url"),
                "publicationDate": src.get("publicationDate"),
                "retrievedAt": src.get("retrievedAt"),
                "contentSha256": src.get("contentSha256"),
                "sourceAuthority": src.get("sourceAuthority"),
            },
            "uncertaintyDisclosure": model["uncertaintyDisclosure"],
            "limitations": SERIES_LIMITATIONS,
            **est,
        }

    def national_estimate(self, *, source=None, at=None, include_comparison=True):
        snap = self._load_snapshot()
        series_id = self._resolve_source(snap, source, scope_id=DEMOGRAPHIC_COUNTRY_ID)
        at_iso = self._parse_at(at)
        primary = self._build_estimate_payload(snap, DEMOGRAPHIC_COUNTRY_ID, "india", "country", series_id, at_iso)
        if include_comparison:
            alt_id = "un-wpp-2024-medium" if series_id == "mohfw-ncp-2020" else "mohfw-ncp-2020"
            if alt_id in snap["models"]:
                alt = self._build_estimate_payload(snap, DEMOGRAPHIC_COUNTRY_ID, "india", "country", alt_id, at_iso)
                primary["comparisonSeries"] = {
                    "seriesId": alt_id,
                    "sourceSeries": alt["sourceSeries"],
                    "sourceEdition": alt["sourceEdition"],
                    "estimatedPopulationRounded": alt["estimatedPopulationRounded"],
                    "netChangePerDay": alt["netChangePerDay"],
                    "slopePerSecond": alt["slopePerSecond"],
                    "differenceFromPrimary": alt["estimatedPopulationRounded"] - primary["estimatedPopulationRounded"],
                    "methodologicalNote": (
                        "UN WPP 2024 Medium incorporates 2011-2023 fertility/mortality updates and international migration; "
                        "MoHFW July 2020 uses Census 2011 base, pre-2020 SRS trajectories, and assumes negligible international migration. "
                        "Series are preserved separately and never averaged."
                    ),
                }
        return primary

    def jurisdiction_estimate(self, name, *, at=None):
        snap = self._load_snapshot()
        jid, canonical, jtype = self._resolve_scope(snap, name)
        at_iso = self._parse_at(at)
        if jid == DEMOGRAPHIC_COUNTRY_ID:
            return self.national_estimate(at=at_iso)
        payload = self._build_estimate_payload(snap, jid, canonical, jtype, "mohfw-ncp-2020", at_iso)
        # Include historical Census 2011 & crime denominator comparisons cleanly from Phase 4/5 without mixing series
        payload["historicalDenominators"] = self._historical_denominators(canonical)
        return payload

    def all_jurisdictions_estimates(self, *, at=None):
        snap = self._load_snapshot()
        at_iso = self._parse_at(at)
        items = []
        for j in snap["jurisdictions"]:
            est = self._build_estimate_payload(snap, j["id"], j["canonicalName"], j["jurisdictionType"], "mohfw-ncp-2020", at_iso)
            items.append({
                "jurisdictionId": j["id"],
                "name": j["canonicalName"],
                "jurisdictionType": j["jurisdictionType"],
                "estimatedPopulation": est["estimatedPopulation"],
                "estimatedPopulationRounded": est["estimatedPopulationRounded"],
                "slopePerSecond": est["slopePerSecond"],
                "netChangePerDay": est["netChangePerDay"],
                "netChangePerYear": est["netChangePerYear"],
                "annualizedGrowthPercent": est["annualizedGrowthPercent"],
                "coverageQualification": est["coverageQualification"],
                "coverageDescription": est["coverageDescription"],
                "interval": est["interval"],
                "estimationTimestamp": est["estimationTimestamp"],
                "serverTimestamp": est["serverTimestamp"],
            })
        return {
            "jurisdictions": items,
            "count": len(items),
            "seriesId": "mohfw-ncp-2020",
            "acceptedDemographicRevisionId": snap["revision"]["id"],
            "serverTimestamp": datetime.now(timezone.utc).isoformat(),
            "limitations": SERIES_LIMITATIONS,
        }

    def series(self, scope="national", *, source=None, from_year=2011, to_year=2036):
        snap = self._load_snapshot()
        jid, canonical, jtype = self._resolve_scope(snap, scope)
        series_id = self._resolve_source(snap, source, scope_id=jid)
        if jid != DEMOGRAPHIC_COUNTRY_ID and series_id != "mohfw-ncp-2020":
            raise APIError("DEMOGRAPHIC_COVERAGE_UNAVAILABLE", "UN WPP 2024 provides national India coverage only; select MoHFW for State/UT projections.", 400)
        if not (1900 <= from_year <= to_year <= 2100):
            raise APIError("INVALID_YEAR_RANGE", "Specify a valid fromYear <= toYear range.", 400)
        pts = [p for p in snap["byScopeSeries"].get((jid, series_id), []) if from_year <= p["referenceYear"] <= to_year]
        now_dt = datetime.now(timezone.utc)
        historical = []
        projected = []
        for p in pts:
            dt = parse_timestamp(p["referenceDate"])
            item = {
                "referenceDate": p["referenceDate"],
                "referenceYear": p["referenceYear"],
                "value": p["value"],
                "maleValue": p.get("maleValue"),
                "femaleValue": p.get("femaleValue"),
                "originalValue": p["originalValue"],
                "originalUnit": p["originalUnit"],
                "observationId": p["id"],
                "classification": "historical-projection-anchor" if dt <= now_dt else "future-projection",
            }
            if dt <= now_dt:
                historical.append(item)
            else:
                projected.append(item)
        model = snap["models"][series_id]
        return {
            "jurisdictionId": jid,
            "jurisdictionName": canonical,
            "jurisdictionType": jtype,
            "seriesId": series_id,
            "sourceSeries": model["sourceSeries"],
            "sourceEdition": model["sourceEdition"],
            "modelId": model["id"],
            "coverageQualification": pts[0]["coverageQualification"] if pts else "unavailable",
            "historicalAnchors": historical,
            "futureProjections": projected,
            "historicalDenominators": self._historical_denominators(canonical if jid != DEMOGRAPHIC_COUNTRY_ID else None),
            "limitations": SERIES_LIMITATIONS,
        }

    def _historical_denominators(self, state_name=None):
        """Return historical Census 2011 and crime-year denominators without altering historical crime snapshots."""
        from phase4.reader import TemporalReader
        from phase5.reader import published, OfficialReader
        has_official = bool(published(self.database))
        reader = OfficialReader(self.database) if has_official else TemporalReader(self.database)
        if state_name is None:
            # National compatibility summary
            pops_2022 = reader.population(year=2022)
            pop22_sum = sum(p["value"] for p in pops_2022 if p.get("availability") == "available")
            out = [{"year": 2022, "populationPersons": pop22_sum, "classification": "historical-crime-denominator", "source": "Retained 2022 crime snapshot denominator"}]
            if has_official:
                pops_2024 = reader.population(year=2024)
                pop24_sum = sum(p["value"] for p in pops_2024 if p.get("availability") == "available")
                out.append({"year": 2024, "populationPersons": pop24_sum, "classification": "official-ncrb-2024-denominator", "source": "NCRB CII 2024 Table 1A.3 (MoHFW July 2020 mid-year rounded 0.1 lakh)"})
            return out
        entries = []
        for yr in (2011, 2022, 2024) if has_official else (2011, 2022):
            rows = reader.population(state_name, year=yr)
            if rows:
                r = rows[0]
                entries.append({
                    "year": yr,
                    "populationPersons": r.get("value"),
                    "availability": r["availability"],
                    "classification": "historical-observed-census" if yr == 2011 else ("official-ncrb-2024-denominator" if yr == 2024 else "historical-crime-denominator"),
                    "qualityFlags": r.get("qualityFlags", []),
                    "unavailableReason": r.get("unavailableReason"),
                })
        # Also evaluate whether 2023 MoHFW July 1 denominator + 2023 NCRB registered cases produces a qualified derived rate
        if has_official:
            snap = self._load_snapshot()
            jid = snap["byName"][state_name]["id"]
            pts = snap["byScopeSeries"].get((jid, "mohfw-ncp-2020"), [])
            jul_2023 = next((p for p in pts if p["referenceDate"].startswith("2023-07-01")), None)
            crime_2023 = reader.observations(state_name, year=2023, metric="registered_cases")
            total_2023 = next((c for c in crime_2023 if c.get("categoryId") == "ci:category:official-total-ipc-sll-2022-2023"), None)
            if jul_2023 and total_2023 and total_2023.get("value") is not None:
                entries.append({
                    "year": 2023,
                    "populationPersons": jul_2023["value"],
                    "femalePopulationPersons": jul_2023.get("femaleValue"),
                    "availability": "available",
                    "classification": "derived-compatible-2023-denominator",
                    "derivedCrimeRatePer100k": round(total_2023["value"] / jul_2023["value"] * 100000.0, 2),
                    "source": "MoHFW NCP July 2020 Table 11 (1st July 2023) joined to NCRB 2023 registered cases; derived rate, not source-published",
                })
        return entries

    def metadata(self):
        snap = self._load_snapshot()
        from phase7.cade_demographic import demographic_status
        coverage_counts = {}
        for j in snap["jurisdictions"]:
            pts = snap["byScopeSeries"].get((j["id"], "mohfw-ncp-2020"), [])
            if pts:
                q = pts[0]["coverageQualification"]
                coverage_counts[q] = coverage_counts.get(q, 0) + 1
        return {
            "acceptedDemographicRevisionId": snap["revision"]["id"],
            "publicationSequence": snap["schema"]["publicationSequence"],
            "publishedAt": snap["schema"].get("publishedAt"),
            "primaryNationalSeries": "un-wpp-2024-medium",
            "comparisonNationalSeries": "mohfw-ncp-2020",
            "primarySubnationalSeries": "mohfw-ncp-2020",
            "models": list(snap["models"].values()),
            "sources": snap["sourcesList"],
            "revisions": snap["revisions"],
            "jurisdictionCoverageSummary": {
                "totalJurisdictions": len(snap["jurisdictions"]),
                "supported": sum(coverage_counts.values()),
                "byQualification": coverage_counts,
            },
            "synchronization": demographic_status(),
            "limitations": SERIES_LIMITATIONS,
        }

    def graph_neighborhood(self, scope="national", *, series_id=None):
        snap = self._load_snapshot()
        jid, canonical, _ = self._resolve_scope(snap, scope)
        series_id = self._resolve_source(snap, series_id, scope_id=jid)
        pts = snap["byScopeSeries"].get((jid, series_id), [])
        # Keep neighborhood bounded (<= 80 nodes) using key anchor years around 2011..2036
        anchor_years = {2011, 2021, 2022, 2024, 2026, 2031, 2036}
        selected = [p for p in pts if p["referenceYear"] in anchor_years and "-07-01" in p["referenceDate"]]
        if not selected:
            selected = pts[:12]
        rev_id = snap["revision"]["id"]
        ids = {jid, rev_id, snap["models"][series_id]["id"]}
        ids.update(p["id"] for p in selected)
        ids.update(p["boundaryId"] for p in selected if p.get("boundaryId"))
        artifacts = {a for p in selected for a in p["sourceArtifacts"]}
        ids.update(s["id"] for s in snap["sourcesList"] if s["artifact"] in artifacts)
        owners = ["crime-intel-phase4-v1", OWNER_P7]
        nodes = self._run(q7.DEMOGRAPHIC_GRAPH_NODES, ids=sorted(ids), owners=owners, limit=80)
        links = self._run(q7.DEMOGRAPHIC_GRAPH_EDGES, ids=sorted(ids), owners=owners, limit=200)
        return {
            "scope": canonical,
            "seriesId": series_id,
            "revisionId": rev_id,
            "nodes": [
                {
                    **r["node"],
                    "group": next(l for l in r["labels"] if l != "TemporalEntity"),
                    "label": r["node"].get("modelName")
                    or r["node"].get("canonicalName")
                    or r["node"].get("title")
                    or f"{r['node'].get('referenceDate', '')[:10]} ({r['node'].get('value', '')})",
                }
                for r in nodes
            ],
            "links": links,
            "persistedRelationshipCount": len(links),
        }
