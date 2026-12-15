"""Deterministic Phase 7 demographic graph plan builder and validator."""
import hashlib
import json
import math
from datetime import datetime

from phase4.plan import registry as jurisdiction_registry
from phase7.acquisition import STORE, load_local_acquired
from phase7.extraction import extract_all
from phase7.schema import (
    DEMOGRAPHIC_COUNTRY_ID,
    DEMOGRAPHIC_SCHEMA_ID,
    LABELS_P7,
    MIGRATION_VERSION_P7,
    OWNER_P7,
    RELATIONSHIPS_P7,
    REQUIRED_P7,
    SCHEMA_VERSION_P7,
)
from recovery.assets import ROOT, content_hash, sha256


def _verified_bundle(entries, store):
    norm_file = ROOT / ".recovery-local/phase7/normalized/demographic.json"
    manifest_file = ROOT / "phase7/manifests/normalized.json"
    if store == STORE and norm_file.exists() and manifest_file.exists():
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        if sha256(norm_file) == manifest.get("fileSha256"):
            bundle = json.loads(norm_file.read_text(encoding="utf-8"))
            if (
                content_hash(bundle) == manifest.get("contentSha256")
                and all(
                    bundle["series"][e["seriesId"]]["sourceSha256"] == e["sha256"]
                    for e in entries
                    if e.get("seriesId") in bundle.get("series", {})
                )
            ):
                return bundle
    return extract_all(persist=False, entries=entries, store=store)


def identity_p7(kind, *parts):
    digest = hashlib.sha256(json.dumps(parts, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()[:32]
    return f"ci7:{kind}:{digest}"


def node_p7(label, identifier, **properties):
    props = {"id": identifier, "owner": OWNER_P7, "schemaVersion": SCHEMA_VERSION_P7, **properties}
    return {"label": label, "properties": props}


def edge_p7(kind, source, target):
    return {"type": kind, "source": source, "target": target, "id": identity_p7("edge", kind, source, target), "owner": OWNER_P7}


def build_demographic_plan(*, bundle=None, entries=None, store=STORE, synthetic=False):
    entries = entries if entries is not None else load_local_acquired(store=store)
    bundle = bundle if bundle is not None else _verified_bundle(entries, store)
    content_sha = content_hash(bundle)
    revision_id = identity_p7("revision", content_sha, MIGRATION_VERSION_P7)

    nodes = []
    edges = []

    # National Jurisdiction node (Phase 4 Jurisdictions hold the 36 States/UTs)
    nodes.append(
        node_p7(
            "Jurisdiction",
            DEMOGRAPHIC_COUNTRY_ID,
            canonicalName="india",
            jurisdictionType="country",
            countryId="IN",
            aliases=["all india", "republic of india"],
            identityStatus="national-aggregate-identity",
            qualityFlags=[],
        )
    )

    by_source_id = {e["id"]: e for e in entries}
    source_ids = {}
    for entry in entries:
        artifact = f"sha256:{entry['sha256']}"
        sid = identity_p7("source", entry["id"], entry["sha256"])
        source_ids[entry["id"]] = sid
        props = dict(
            artifact=artifact,
            contentSha256=entry["sha256"],
            sourceAuthority=entry["sourceAuthority"],
            provenanceStatus="official-source-verified",
            publicationDateStatus=entry.get("publicationDateStatus", "unknown"),
            retrievalDateStatus="verified",
            retrievedAt=entry["retrievedAt"],
            title=entry["title"],
            publisher=entry["publisher"],
            edition=entry["edition"],
            url=entry["url"],
            redistributionStatus="owner-local-full-artifact-retained",
        )
        if entry.get("publicationDate"):
            props["publicationDate"] = entry["publicationDate"]
        nodes.append(node_p7("SourceRelease", sid, **props))
        edges.append(edge_p7("BELONGS_TO_RELEASE", revision_id, sid))

    model_specs = [
        {
            "id": "ci7:projection-model:mohfw-ncp-2020-piecewise-linear-v1",
            "seriesId": "mohfw-ncp-2020",
            "sourceId": "mohfw-ncp-2011-2036",
            "modelName": "MoHFW Technical Group 2011-2036 Piecewise-Linear Interpolation",
            "sourceSeries": "MoHFW / National Commission on Population (July 2020)",
            "sourceEdition": by_source_id["mohfw-ncp-2011-2036"]["edition"],
            "projectionVariant": "central-technical-group",
            "methodology": by_source_id["mohfw-ncp-2011-2036"]["methodology"],
            "interpolationMethod": "piecewise-linear-utc-seconds",
            "validFrom": "2011-03-01T00:00:00+05:30",
            "validUntil": "2036-10-01T00:00:00+05:30",
            "uncertaintyDisclosure": "Official report publishes single central variant without numerical confidence intervals; North-East 7 states (excl. Assam) are prorated using constant Census 2011 shares; Goa and 6 UTs use least-squares exponential projection.",
        },
        {
            "id": "ci7:projection-model:un-wpp-2024-medium-piecewise-linear-v1",
            "seriesId": "un-wpp-2024-medium",
            "sourceId": "un-wpp-2024-medium-indicators",
            "modelName": "UN WPP 2024 Medium Variant Piecewise-Linear Interpolation",
            "sourceSeries": "United Nations World Population Prospects 2024 (Medium Variant)",
            "sourceEdition": by_source_id["un-wpp-2024-medium-indicators"]["edition"],
            "projectionVariant": "Medium",
            "methodology": by_source_id["un-wpp-2024-medium-indicators"]["methodology"],
            "interpolationMethod": "piecewise-linear-utc-seconds",
            "validFrom": "2011-01-01T00:00:00+00:00",
            "validUntil": "2037-01-01T00:00:00+00:00",
            "uncertaintyDisclosure": "Medium variant point trajectory shown for national methodological comparison against MoHFW July 2020; probabilistic prediction intervals are not interpolated across dates.",
        },
    ]

    models_by_series = {}
    for spec in model_specs:
        mid = spec["id"]
        models_by_series[spec["seriesId"]] = mid
        nodes.append(
            node_p7(
                "ProjectionModel",
                mid,
                modelName=spec["modelName"],
                seriesId=spec["seriesId"],
                sourceSeries=spec["sourceSeries"],
                sourceEdition=spec["sourceEdition"],
                projectionVariant=spec["projectionVariant"],
                methodology=spec["methodology"],
                interpolationMethod=spec["interpolationMethod"],
                validFrom=spec["validFrom"],
                validUntil=spec["validUntil"],
                uncertaintyDisclosure=spec["uncertaintyDisclosure"],
                revisionId=revision_id,
            )
        )
        edges.append(edge_p7("DERIVED_FROM", mid, revision_id))

    boundaries_added = set()
    jurisdictions_by_id = {j["id"]: j for j in jurisdiction_registry()}

    def ensure_boundary(jid, series_id, qual, desc):
        bid = identity_p7("boundary", jid, series_id)
        if bid not in boundaries_added:
            boundaries_added.add(bid)
            nodes.append(
                node_p7(
                    "BoundaryVersion",
                    bid,
                    jurisdictionId=jid,
                    boundaryContext=f"{series_id}:{qual}",
                    verificationStatus="official-source-table-mapped",
                    description=desc,
                    coverageQualification=qual,
                )
            )
            edges.append(edge_p7("HAS_BOUNDARY_VERSION", jid, bid))
        return bid

    logical_keys = []
    for series_id, series_data in bundle["series"].items():
        source_meta = by_source_id[series_data["sourceId"]]
        model_id = models_by_series[series_id]
        artifact = f"sha256:{series_data['sourceSha256']}"
        for scope, points in series_data["pointsByScope"].items():
            for pt in points:
                jid = pt["jurisdictionId"]
                qual = pt["coverageQualification"]
                bid = ensure_boundary(jid, series_id, qual, pt["coverageDescription"])
                lkey = identity_p7("pop", jid, series_id, pt["referenceDate"])
                oid = identity_p7("observation", lkey, revision_id)
                logical_keys.append(lkey)
                flags = [qual]
                if synthetic:
                    flags.append("SYNTHETIC_TEST_ONLY")
                obs_props = dict(
                    logicalKey=lkey,
                    jurisdictionId=jid,
                    referenceYear=pt["referenceYear"],
                    referenceDate=pt["referenceDate"],
                    seriesId=series_id,
                    projectionVariant=source_meta["projectionVariant"],
                    modelId=model_id,
                    metricType="population",
                    unit="persons",
                    availability="available",
                    observationMethod="projected",
                    sourceAuthority="synthetic-test-only" if synthetic else source_meta["sourceAuthority"],
                    validationStatus="source-verified",
                    revisionId=revision_id,
                    sourceArtifacts=[artifact],
                    sourceLocator=json.dumps(pt["sourceLocator"], sort_keys=True),
                    transformation="Original thousands converted to integer persons (* 1000)",
                    coverageQualification=qual,
                    coverageDescription=pt["coverageDescription"],
                    boundaryId=bid,
                    value=pt["value"],
                    originalValue=pt["originalValue"],
                    originalUnit=pt["originalUnit"],
                    qualityFlags=flags,
                )
                if pt.get("maleValue") is not None:
                    obs_props["maleValue"] = pt["maleValue"]
                if pt.get("femaleValue") is not None:
                    obs_props["femaleValue"] = pt["femaleValue"]
                nodes.append(node_p7("PopulationObservation", oid, **obs_props))
                edges.append(edge_p7("HAS_POPULATION_OBSERVATION", jid, oid))
                edges.append(edge_p7("APPLIES_TO_BOUNDARY", oid, bid))
                edges.append(edge_p7("PROJECTED_USING", oid, model_id))
                edges.append(edge_p7("DERIVED_FROM", oid, revision_id))

    logical_keys.sort()
    nodes.append(
        node_p7(
            "DatasetRevision",
            revision_id,
            datasetSha256=content_sha,
            sourceContentSha256=content_sha,
            transformationVersion=MIGRATION_VERSION_P7,
            revisionStatus="reconciled",
            correctionDescription="Initial Phase 7 authoritative demographic projections (MoHFW NCP 2011-2036 + UN WPP 2024 Medium)",
            logicalKeys=logical_keys,
        )
    )
    nodes.append(
        node_p7(
            "GraphSchema",
            DEMOGRAPHIC_SCHEMA_ID,
            activeRevisionId=revision_id,
            migrationVersion=MIGRATION_VERSION_P7,
            status="complete",
            publicationSequence=1,
            compatibilityLogicalKeys=logical_keys,
        )
    )
    edges.append(edge_p7("HAS_ACCEPTED_REVISION", DEMOGRAPHIC_SCHEMA_ID, revision_id))

    plan = {
        "schemaVersion": SCHEMA_VERSION_P7,
        "migrationVersion": MIGRATION_VERSION_P7,
        "owner": OWNER_P7,
        "demographicRevisionId": revision_id,
        "sourceHashes": {e["id"]: e["sha256"] for e in entries},
        "nodes": sorted(nodes, key=lambda n: n["properties"]["id"]),
        "relationships": sorted(edges, key=lambda r: r["id"]),
    }
    plan["planSha256"] = content_hash({k: v for k, v in plan.items() if k != "planSha256"})
    return validate_demographic_plan(plan)


def validate_demographic_plan(plan):
    if plan.get("schemaVersion") != SCHEMA_VERSION_P7 or plan.get("owner") != OWNER_P7:
        raise ValueError("Invalid Phase 7 plan ownership or schemaVersion")
    body = {k: v for k, v in plan.items() if k != "planSha256"}
    if plan.get("planSha256") != content_hash(body):
        raise ValueError("Phase 7 plan checksum mismatch")
    by_id = {n["properties"].get("id"): n for n in plan["nodes"]}
    if len(by_id) != len(plan["nodes"]) or len({r["id"] for r in plan["relationships"]}) != len(plan["relationships"]):
        raise ValueError("Duplicate Phase 7 node or edge identity")

    known_jurisdictions = {j["id"] for j in jurisdiction_registry()} | {DEMOGRAPHIC_COUNTRY_ID}
    logical_seen = set()
    for n in plan["nodes"]:
        label, p = n["label"], n["properties"]
        if label not in LABELS_P7 or not p.get("id") or p.get("owner") != OWNER_P7 or p.get("schemaVersion") != SCHEMA_VERSION_P7:
            raise ValueError(f"Invalid Phase 7 node: {label}")
        for req in REQUIRED_P7[label]:
            if req not in p:
                raise ValueError(f"Missing Phase 7 required property {req} on {label}")
        for v in p.values():
            if v is None or isinstance(v, dict) or (isinstance(v, float) and not math.isfinite(v)):
                raise ValueError("Unsupported or nonfinite Phase 7 property value")
        if label == "PopulationObservation":
            key = (p["logicalKey"], p["revisionId"])
            if key in logical_seen:
                raise ValueError("Duplicate Phase 7 population observation slot")
            logical_seen.add(key)
            if p["jurisdictionId"] not in known_jurisdictions:
                raise ValueError(f"Unknown jurisdiction in demographic observation: {p['jurisdictionId']}")
            if datetime.fromisoformat(p["referenceDate"]).tzinfo is None:
                raise ValueError("Demographic referenceDate requires timezone")
            if p["unit"] != "persons" or type(p["value"]) is not int or p["value"] < 0:
                raise ValueError("Demographic population must be nonnegative integer persons")
        if label == "ProjectionModel":
            if datetime.fromisoformat(p["validFrom"]).tzinfo is None or datetime.fromisoformat(p["validUntil"]).tzinfo is None:
                raise ValueError("ProjectionModel validity bounds require timezone")

    outgoing = {nid: [] for nid in by_id}
    incoming = {nid: [] for nid in by_id}
    for r in plan["relationships"]:
        if r["type"] not in RELATIONSHIPS_P7 or r["owner"] != OWNER_P7 or r["id"] != identity_p7("edge", r["type"], r["source"], r["target"]):
            raise ValueError(f"Invalid Phase 7 edge: {r}")
        if r["target"] not in by_id:
            raise ValueError(f"Missing target node for edge {r}")
        src_allowed, dst_label = RELATIONSHIPS_P7[r["type"]]
        src_allowed = (src_allowed,) if isinstance(src_allowed, str) else src_allowed
        if r["source"] in by_id:
            if by_id[r["source"]]["label"] not in src_allowed:
                raise ValueError(f"Invalid source label for {r['type']}")
        elif r["type"] not in ("HAS_BOUNDARY_VERSION", "HAS_POPULATION_OBSERVATION") or r["source"] not in known_jurisdictions:
            raise ValueError(f"Orphan Phase 7 relationship source: {r}")
        if by_id[r["target"]]["label"] != dst_label:
            raise ValueError(f"Invalid target label for {r['type']}")
        if r["source"] in outgoing:
            outgoing[r["source"]].append(r)
        incoming[r["target"]].append(r)

    schema = by_id.get(DEMOGRAPHIC_SCHEMA_ID, {}).get("properties", {})
    if schema.get("status") != "complete" or schema.get("activeRevisionId") != plan["demographicRevisionId"]:
        raise ValueError("Invalid Phase 7 accepted demographic schema marker")
    accepted_edges = [r["target"] for r in outgoing.get(DEMOGRAPHIC_SCHEMA_ID, []) if r["type"] == "HAS_ACCEPTED_REVISION"]
    if accepted_edges != [plan["demographicRevisionId"]]:
        raise ValueError("Demographic GraphSchema edge/pointer mismatch")
    return plan
