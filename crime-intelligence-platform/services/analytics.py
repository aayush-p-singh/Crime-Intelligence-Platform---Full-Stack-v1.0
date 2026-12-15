"""Authoritative historical descriptive calculations shared by every application surface."""
import math
from datetime import datetime, timezone
from api_errors import APIError
from graph.neo4j_connection import STATES_QUERY, RELATIONSHIPS_QUERY
from recovery.data import EXPECTED_NAMES, normalize

SOURCE = "Retained historical NCRB-derived project dataset, reconciled during Phase 2"
LIMITATIONS = ["Repository reconciliation is not independent certification of official source accuracy.",
               "Registered crimes are reported cases, not all actual crime incidence.",
               "Historical coverage is 2020–2022; no current crime statistics are available."]
METRICS = {"totalCrime": {"field": "crime2022", "unit": "registered cases", "year": 2022},
           "womenCrime": {"field": "womenCrime", "unit": "reported cases against women", "year": 2022},
           "crimeRate": {"field": "crimeRate", "unit": "registered cases per lakh persons", "year": 2022},
           "chargesheetRate": {"field": "chargesheetRate", "unit": "percent, source-published denominator", "year": 2022}}


def finite(value):
    return value if type(value) in {int, float} and math.isfinite(value) else None


def growth(current, previous):
    current, previous = finite(current), finite(previous)
    return None if current is None or previous is None or previous == 0 else (current - previous) / previous * 100


def compatible_rate(cases, persons, *, crime_year, population_year, boundary_compatible):
    cases, persons = finite(cases), finite(persons)
    if cases is None or persons is None or persons <= 0 or crime_year != population_year or not boundary_compatible:
        return None
    return cases / persons * 100000


class AnalyticsService:
    def __init__(self, database):
        self.database = database

    @property
    def reader_mode(self):
        return getattr(getattr(self.database, "config", None), "reader_mode", "legacy")

    def modern(self, year=None):
        if self.reader_mode != 'temporal':
            return None
        from phase5.reader import published, ModernAnalytics
        from flask import has_request_context, g
        if has_request_context():
            key = '_official_snapshot_present'
            if not hasattr(g, key): setattr(g, key, bool(published(self.database)))
            available = getattr(g, key)
        else:
            available = bool(published(self.database))
        return ModernAnalytics(self, year) if available else None

    def temporal_reader(self):
        modern = self.modern()
        if modern:
            return modern.reader
        from phase4.reader import TemporalReader
        return TemporalReader(self.database)

    def states(self):
        modern = self.modern()
        if modern: return modern.states()
        try:
            raw = self.temporal_reader().compatibility_states() if self.reader_mode == "temporal" else [row["state"] for row in self.database.run_query(STATES_QUERY)]
        except ValueError:
            raise APIError("TEMPORAL_GRAPH_INVALID", "Accepted temporal evidence is unavailable or incomplete.", 503) from None
        states = [self.serialize(record) for record in raw]
        names = [row["name"] for row in states]
        if len(names) != 36 or set(names) != set(EXPECTED_NAMES):
            raise APIError("INCOMPLETE_HISTORICAL_BASELINE", "Historical jurisdiction coverage is incomplete.", 503)
        return states

    @staticmethod
    def serialize(raw):
        numeric = {key: finite(raw.get(key)) for key in
                   ("crime2020", "crime2021", "crime2022", "crimeRate", "womenCrime", "chargesheetRate",
                    "population2022", "population2022Persons", "population2011", "womenCrimePercent")}
        boundary_ok = "CENSUS_2011_BOUNDARY_INCOMPATIBLE_WITH_2022" not in raw.get("dataQuality", [])
        return {"name": raw["name"], **numeric, "totalCrime": numeric["crime2022"],
                "crimePer100k": None,
                "legacyCensusCrimeRate": finite(raw.get("crimePer100k")) if boundary_ok else None,
                "risk": None, "riskLevel": None, "referenceYear": 2022, "referenceYears": [2020, 2021, 2022],
                "population2022Unit": "lakh", "population2022ReferenceYear": 2022,
                "population2011ReferenceYear": 2011, "boundaryCompatible2011": boundary_ok,
                "availability": {**{key: value is not None for key, value in numeric.items()}, "crimePer100k": False, "riskLevel": False},
                "source": SOURCE, "sourceCertified": False, "sourceRevision": raw.get("recoveryContentSha256"),
                "quality": raw.get("dataQuality", []), "limitations": LIMITATIONS,
                "history": [{"name": str(year), "year": year, "value": numeric[f"crime{year}"], "unit": "registered cases"} for year in (2020, 2021, 2022)],
                "yearOverYear": [{"fromYear": a, "toYear": b, "percent": growth(numeric[f"crime{b}"], numeric[f"crime{a}"])} for a, b in ((2020, 2021), (2021, 2022))]}

    def state(self, name):
        canonical = normalize(name)
        if canonical not in EXPECTED_NAMES:
            raise APIError("STATE_NOT_FOUND", "Jurisdiction not found in the historical baseline.", 404)
        return next(row for row in self.states() if row["name"] == canonical)

    def comparison(self, first, second):
        if normalize(first) == normalize(second):
            raise APIError("DISTINCT_STATES_REQUIRED", "Select two distinct jurisdictions.")
        states = {row["name"]: row for row in self.states()}
        names = [normalize(first), normalize(second)]
        if any(name not in states for name in names):
            raise APIError("STATE_NOT_FOUND", "Jurisdiction not found in the historical baseline.", 404)
        return [states[name] for name in names]

    @staticmethod
    def aggregate(rows, expected=36):
        def complete_sum(key):
            values = [finite(row.get(key)) for row in rows]
            return sum(values) if rows and all(v is not None for v in values) else None
        history = [{"name": str(y), "year": y, "value": complete_sum(f"crime{y}"), "unit": "registered cases"} for y in (2020, 2021, 2022)]
        population, crimes = complete_sum("population2022Persons"), complete_sum("crime2022")
        rate = compatible_rate(crimes, population, crime_year=2022, population_year=2022, boundary_compatible=True)
        return {"totalCrime": crimes, "totalWomenCrime": complete_sum("womenCrime"),
                "combinedHistoricalCrime": sum(h["value"] for h in history) if all(h["value"] is not None for h in history) else None,
                "derivedCrimeRate": rate, "averageCrimeRate": None, "averageChargesheetRate": None,
                "population2022Persons": population, "referenceYear": 2022, "history": history,
                "coverage": {"jurisdictions": len(rows), "expected": expected, "complete": len(rows) == expected,
                             "available": {k: sum(finite(r.get(k)) is not None for r in rows) for k in ("crime2020", "crime2021", "crime2022", "womenCrime", "population2022Persons")}},
                "metricNotes": {"derivedCrimeRate": "2022 registered crimes / retained projected 2022 persons × 100000; not the source-published national rate.",
                                "averageCrimeRate": "Unweighted state-rate average is not a national crime rate.",
                                "averageChargesheetRate": "National chargesheet denominator unavailable; state percentages are not averaged."},
                "source": SOURCE, "limitations": LIMITATIONS}

    def national(self):
        modern = self.modern()
        if modern: return modern.national()
        return self.aggregate(self.states())

    def rankings(self, metric, limit=10):
        if metric not in METRICS or type(limit) is not int or not 1 <= limit <= 36:
            raise APIError("INVALID_METRIC", "Unsupported metric or ranking limit.")
        return [{"name": row["name"], "value": row[metric], **METRICS[metric], "year": row["referenceYear"], "field": METRICS[metric]["field"] if row["referenceYear"] == 2022 else metric} for row in
                sorted((s for s in self.states() if s[metric] is not None), key=lambda s: (-s[metric], s["name"]))[:limit]]

    def graph(self, state):
        modern = self.modern()
        if modern:
            from flask import has_request_context, request
            try:
                return modern.graph(state, request.args.get('category') if has_request_context() else None)
            except ValueError:
                raise APIError('INVALID_GRAPH_FILTER', 'Invalid graph jurisdiction/category filter.') from None
        if self.reader_mode == "temporal":
            self.state(state)  # Same public jurisdiction validation and availability semantics.
            try:
                return self.temporal_reader().graph(state)
            except ValueError:
                raise APIError("TEMPORAL_GRAPH_INVALID", "Temporal graph neighborhood unavailable.", 503) from None
        record = self.state(state)
        count = self.database.run_query(RELATIONSHIPS_QUERY)[0]["count"]
        if count != 0:
            from phase4.graph import verify_compatible
            verify_compatible(self.database.config.recovery_config_path, reader_mode='legacy')
        return {"nodes": [{"id": record["name"], "label": record["name"].title(), "group": "State", "type": "stored-jurisdiction", **record}],
                "links": [], "persistedRelationshipCount": count, "representation": "stored-state-node", "readerMode": "legacy",
                "notice": "The recovered database contains 36 State nodes and zero persisted relationships." if count == 0 else f"Legacy State projection selected; no links displayed. The database contains {count} additional persisted relationships, not validated by this legacy projection. Select temporal reader to validate and inspect statistical/provenance links."}

    def report(self, names=None):
        modern = self.modern()
        if modern: return modern.report(names)
        if names is None:
            rows, expected = self.states(), 36
        elif len(names) == 1:
            rows, expected = [self.state(names[0])], 1
        elif len(names) == 2:
            rows, expected = self.comparison(*names), 2
        else:
            raise APIError("INVALID_REPORT_SCOPE", "Report requires national, one-state or two-state scope.")
        return {"schemaVersion": 1, "scope": "National" if names is None else " / ".join(row["name"] for row in rows),
                "generatedAt": datetime.now(timezone.utc).isoformat(), "referencePeriod": "2020–2022",
                "metrics": self.aggregate(rows, expected), "states": rows, "source": SOURCE, "sourceUrls": [],
                "limitations": [*LIMITATIONS, "Experimental classifications are not validated predictive accuracy or individual criminality assessments."],
                "populationDenominator": "Retained projected 2022 population; population2022 in lakh; explicit person conversion. Census 2011 is not used for a same-year rate.",
                "metricDefinitions": METRICS}
