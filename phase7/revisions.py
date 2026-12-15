"""Immutable demographic successor revisions and explicit selection rollback."""
import copy

from phase7.graph import accepted_plan, ingest, target
from phase7.plan import edge_p7, identity_p7, node_p7, validate_demographic_plan
from phase7.schema import DEMOGRAPHIC_SCHEMA_ID, MIGRATION_VERSION_P7, OWNER_P7
from recovery.assets import content_hash


def seal(plan):
    plan["nodes"].sort(key=lambda n: n["properties"]["id"])
    plan["relationships"].sort(key=lambda e: e["id"])
    plan["planSha256"] = content_hash({k: v for k, v in plan.items() if k != "planSha256"})
    return validate_demographic_plan(plan)


def successor_demographic_plan(base, updates, new_sources, *, registry_hash, description="Demographic projection revision", synthetic=False):
    """Clone retained demographic observations/models, apply verified updates, and link SUPERSEDES."""
    old_rev = base["demographicRevisionId"]
    by_id = {n["properties"]["id"]: n for n in base["nodes"]}
    prior_obs = {
        n["properties"]["logicalKey"]: n
        for n in base["nodes"]
        if n["label"] == "PopulationObservation" and n["properties"]["revisionId"] == old_rev
    }
    updates = copy.deepcopy(updates)
    digest = content_hash({"base": base["planSha256"], "updates": updates, "sources": new_sources, "registry": registry_hash})
    new_rev = identity_p7("revision", old_rev, digest, MIGRATION_VERSION_P7)
    plan = copy.deepcopy(base)

    for src in new_sources:
        sid = src["properties"]["id"]
        if sid not in by_id:
            plan["nodes"].append(src)
        elif src != by_id[sid]:
            raise ValueError("Existing immutable demographic SourceRelease/ProjectionModel cannot be overwritten")

    selected = copy.deepcopy(prior_obs)
    for u in updates:
        if synthetic != (u["properties"]["sourceAuthority"] == "synthetic-test-only"):
            raise ValueError("Demographic update authority does not match execution policy")
        selected[u["properties"]["logicalKey"]] = u

    for n in selected.values():
        p = n["properties"].copy()
        p["revisionId"] = new_rev
        p["id"] = identity_p7("observation", p["logicalKey"], new_rev)
        plan["nodes"].append({"label": "PopulationObservation", "properties": p})
        plan["relationships"].append(edge_p7("DERIVED_FROM", p["id"], new_rev))
        plan["relationships"].append(edge_p7("HAS_POPULATION_OBSERVATION", p["jurisdictionId"], p["id"]))
        plan["relationships"].append(edge_p7("APPLIES_TO_BOUNDARY", p["id"], p["boundaryId"]))
        plan["relationships"].append(edge_p7("PROJECTED_USING", p["id"], p["modelId"]))

    for n in base["nodes"]:
        if n["label"] == "ProjectionModel":
            plan["relationships"].append(edge_p7("DERIVED_FROM", n["properties"]["id"], new_rev))
    for src in new_sources:
        if src["label"] == "ProjectionModel":
            plan["relationships"].append(edge_p7("DERIVED_FROM", src["properties"]["id"], new_rev))

    release_ids = {e["target"] for e in base["relationships"] if e["type"] == "BELONGS_TO_RELEASE" and e["source"] == old_rev}
    release_ids.update(s["properties"]["id"] for s in new_sources if s["label"] == "SourceRelease")

    plan["nodes"].append(
        node_p7(
            "DatasetRevision",
            new_rev,
            datasetSha256=digest,
            sourceContentSha256=digest,
            transformationVersion=MIGRATION_VERSION_P7,
            revisionStatus="reconciled",
            correctionDescription=description,
            logicalKeys=sorted(selected),
        )
    )
    for rid in sorted(release_ids):
        plan["relationships"].append(edge_p7("BELONGS_TO_RELEASE", new_rev, rid))
    plan["relationships"].append(edge_p7("SUPERSEDES", new_rev, old_rev))

    marker = next(n["properties"] for n in plan["nodes"] if n["properties"]["id"] == DEMOGRAPHIC_SCHEMA_ID)
    marker.update(activeRevisionId=new_rev, publicationSequence=marker["publicationSequence"] + 1)
    plan["relationships"] = [
        e for e in plan["relationships"] if not (e["source"] == DEMOGRAPHIC_SCHEMA_ID and e["type"] == "HAS_ACCEPTED_REVISION")
    ]
    plan["relationships"].append(edge_p7("HAS_ACCEPTED_REVISION", DEMOGRAPHIC_SCHEMA_ID, new_rev))
    plan["demographicRevisionId"] = new_rev
    return seal(plan)


def rollback_demographic_plan(base, target_revision):
    if not any(n["label"] == "DatasetRevision" and n["properties"]["id"] == target_revision for n in base["nodes"]):
        raise ValueError("Demographic rollback target is not a retained revision")
    if target_revision == base["demographicRevisionId"]:
        return None
    plan = copy.deepcopy(base)
    marker = next(n["properties"] for n in plan["nodes"] if n["properties"]["id"] == DEMOGRAPHIC_SCHEMA_ID)
    marker.update(activeRevisionId=target_revision, publicationSequence=marker["publicationSequence"] + 1)
    plan["relationships"] = [
        e for e in plan["relationships"] if not (e["source"] == DEMOGRAPHIC_SCHEMA_ID and e["type"] == "HAS_ACCEPTED_REVISION")
    ]
    plan["relationships"].append(edge_p7("HAS_ACCEPTED_REVISION", DEMOGRAPHIC_SCHEMA_ID, target_revision))
    plan["demographicRevisionId"] = target_revision
    return seal(plan)
