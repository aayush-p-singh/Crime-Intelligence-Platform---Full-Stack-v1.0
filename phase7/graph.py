"""Safe, bounded Phase 7 demographic graph verification, ingestion, rehearsal, and reconstruction."""
import copy
import json
from datetime import datetime, timezone
from pathlib import Path

from neo4j import unit_of_work

from phase4.graph import legacy_integrity
from phase4.plan import registry as jurisdiction_registry
from phase7.plan import build_demographic_plan, validate_demographic_plan
from phase7.schema import (
    DDL_P7,
    DDL_P7_NAMES,
    DEMOGRAPHIC_COUNTRY_ID,
    DEMOGRAPHIC_SCHEMA_ID,
    LABELS_P7,
    OWNER_P7,
    RELATIONSHIPS_P7,
)
from recovery.assets import ROOT
from recovery.graph import connect, read_config, verify_identity
from recovery.local_neo4j import config_for_role

ALLOWED_ROLES = ("primary", "cade-test", "cade-rehearsal", "cade-restore", "cade-logical", "temporal-test", "phase7-restore", "phase7-logical")
RUNTIME_FIELDS = {"ingestedAt", "revisionCreatedAt", "publishedAt"}
LOCAL_P7 = ROOT / ".recovery-local/phase7"


def target(path):
    config = read_config(path)
    if config["role"] not in ALLOWED_ROLES or config_for_role(config["role"])[1] != config:
        raise ValueError("Phase 7 target enrollment rejected")
    return config


def save_plan(plan, home=LOCAL_P7):
    validate_demographic_plan(plan)
    sequence = next(n["properties"]["publicationSequence"] for n in plan["nodes"] if n["properties"]["id"] == DEMOGRAPHIC_SCHEMA_ID)
    suffix = plan["demographicRevisionId"].split(":")[-1]
    path = Path(home) / "plans" / f"{suffix}-{sequence}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(plan, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError("Immutable demographic plan conflict")
    else:
        with path.open("xb") as stream:
            stream.write(payload)
    return path


def load_plan(path, expected_sha=None):
    plan = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_demographic_plan(plan)
    if expected_sha and plan["planSha256"] != expected_sha:
        raise ValueError("Demographic plan checksum mismatch")
    return plan


def accepted_plan(config_path, home=LOCAL_P7):
    config = target(config_path)
    with connect(config) as driver, driver.session(database="neo4j") as session:
        verify_identity(session, config)
        marker = session.run(
            "MATCH (s:GraphSchema {id:$id,owner:$owner}) RETURN properties(s) AS p",
            id=DEMOGRAPHIC_SCHEMA_ID,
            owner=OWNER_P7,
        ).single()
        if not marker:
            return None
        p = marker["p"]
    suffix = p["activeRevisionId"].split(":")[-1]
    plan_file = Path(home) / "plans" / f"{suffix}-{p['publicationSequence']}.json"
    if plan_file.exists():
        return load_plan(plan_file)
    return build_demographic_plan()


def stored_demographic_graph(tx):
    nodes = []
    for row in tx.run(
        "MATCH (n:TemporalEntity {owner:$owner}) RETURN labels(n) AS labels, properties(n) AS properties",
        owner=OWNER_P7,
    ):
        p = dict(row["properties"])
        labels = set(row["labels"])
        if p.get("owner") != OWNER_P7 or "TemporalEntity" not in labels or len(labels) != 2 or len(labels.intersection(LABELS_P7)) != 1:
            raise ValueError("Invalid Phase 7 demographic node")
        label = next(iter(labels.intersection(LABELS_P7)))
        if "ingestedAt" not in p or (label == "DatasetRevision" and "revisionCreatedAt" not in p) or (label == "GraphSchema" and "publishedAt" not in p):
            raise ValueError("Phase 7 operation timestamp missing")
        for key in RUNTIME_FIELDS.intersection(p):
            if not isinstance(p[key], str) or datetime.fromisoformat(p.pop(key)).tzinfo is None:
                raise ValueError("Invalid Phase 7 operation timestamp")
        nodes.append({"label": label, "properties": p})
    edges = []
    for row in tx.run(
        "MATCH (a:TemporalEntity)-[r]->(b:TemporalEntity) WHERE r.owner=$owner "
        "RETURN a.id AS source, b.id AS target, type(r) AS type, properties(r) AS properties",
        owner=OWNER_P7,
    ):
        props = dict(row["properties"])
        if set(props) != {"id", "owner"} or props["owner"] != OWNER_P7:
            raise ValueError("Invalid Phase 7 relationship ownership/properties")
        edges.append({"source": row["source"], "target": row["target"], "type": row["type"], **props})
    return nodes, edges


def compare_demographic(tx, plan, *, allow_partial=False, allow_publish=False):
    legacy_integrity(tx)
    nodes, edges = stored_demographic_graph(tx)
    expected = {n["properties"]["id"]: n for n in plan["nodes"]}
    actual = {n["properties"].get("id"): n for n in nodes}
    expected_edges = {e["id"]: e for e in plan["relationships"]}
    actual_edges = {e["id"]: e for e in edges}
    if len(actual) != len(nodes) or len(actual_edges) != len(edges):
        raise ValueError("Duplicate Phase 7 entities or relationships")
    publish_from = None
    if allow_publish and DEMOGRAPHIC_SCHEMA_ID in actual and actual[DEMOGRAPHIC_SCHEMA_ID] != expected[DEMOGRAPHIC_SCHEMA_ID]:
        old = actual[DEMOGRAPHIC_SCHEMA_ID]["properties"]
        new = expected[DEMOGRAPHIC_SCHEMA_ID]["properties"]
        publish_from = old["activeRevisionId"]
        is_forward = any(e["type"] == "SUPERSEDES" and e["source"] == new["activeRevisionId"] and e["target"] == publish_from for e in plan["relationships"])
        is_rollback = any(n["label"] == "DatasetRevision" and n["properties"]["id"] == new["activeRevisionId"] for n in nodes)
        if new["publicationSequence"] != old["publicationSequence"] + 1 or not (is_forward or is_rollback):
            raise ValueError("Invalid Phase 7 demographic revision transition")
    for nid, rec in actual.items():
        if nid == DEMOGRAPHIC_SCHEMA_ID and publish_from:
            continue
        if nid not in expected or rec != expected[nid]:
            raise ValueError(f"Conflicting or unexpected Phase 7 entity: {nid}")
    for eid, rec in actual_edges.items():
        if publish_from and rec["type"] == "HAS_ACCEPTED_REVISION" and rec["source"] == DEMOGRAPHIC_SCHEMA_ID and rec["target"] == publish_from:
            continue
        if rec != expected_edges.get(eid):
            raise ValueError(f"Conflicting or unexpected Phase 7 relationship: {eid}")
    complete = actual == expected and actual_edges == expected_edges
    if not complete and not allow_partial:
        raise ValueError("Incomplete Phase 7 demographic graph")
    return {
        "complete": complete,
        "managedDemographicNodes": len(nodes),
        "managedDemographicRelationships": len(edges),
        "publishFrom": publish_from,
    }


def verify_schema_p7(session):
    constraints = {r["name"]: dict(r) for r in session.run("SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties RETURN name,type,labelsOrTypes,properties")}
    indexes = {r["name"]: dict(r) for r in session.run("SHOW INDEXES YIELD name,state,labelsOrTypes,properties RETURN name,state,labelsOrTypes,properties")}
    rel_c = constraints.get("ci7_rel_projected_using", {})
    if rel_c.get("labelsOrTypes") != ["PROJECTED_USING"] or rel_c.get("properties") != ["id"] or "UNIQUENESS" not in rel_c.get("type", ""):
        raise ValueError("Required Phase 7 PROJECTED_USING uniqueness constraint missing")
    for idx_name, props in (
        ("ci7_population_series_date", ["owner", "revisionId", "jurisdictionId", "seriesId", "referenceDate"]),
        ("ci7_population_cursor", ["owner", "revisionId", "id"]),
    ):
        row = indexes.get(idx_name, {})
        if row.get("state") != "ONLINE" or row.get("labelsOrTypes") != ["PopulationObservation"] or row.get("properties") != props:
            raise ValueError(f"Phase 7 index {idx_name} missing or not online")
    return {"constraints": 1, "indexes": 2, "online": True}


def ensure_schema_p7(session):
    for stmt in DDL_P7:
        session.run(stmt).consume()
    session.run("CALL db.awaitIndexes(30)").consume()
    return verify_schema_p7(session)


def verify(config_path, plan=None, home=LOCAL_P7):
    config = target(config_path)
    plan = plan or accepted_plan(config_path, home) or build_demographic_plan()
    with connect(config) as driver, driver.session(database="neo4j") as session:
        verify_identity(session, config)
        schema_info = verify_schema_p7(session)
        result = session.execute_read(lambda tx: compare_demographic(tx, plan))
        result.update(
            schema=schema_info,
            acceptedDemographicRevisionId=plan["demographicRevisionId"],
            planSha256=plan["planSha256"],
            role=config["role"],
        )
        return result


def _write_nodes_batched(tx, plan, check, exclude_schema=False):
    stamp = datetime.now(timezone.utc).isoformat()
    for label in LABELS_P7:
        if exclude_schema and label == "GraphSchema":
            continue
        rows = [n["properties"] for n in plan["nodes"] if n["label"] == label]
        for start in range(0, len(rows), 128):
            check()
            tx.run(
                f"UNWIND $rows AS row MERGE (n:TemporalEntity:{label} {{id:row.id}}) ON CREATE SET n += row, n.ingestedAt=$stamp",
                rows=rows[start : start + 128],
                stamp=stamp,
            ).consume()
    tx.run(
        "MATCH (r:DatasetRevision {owner:$owner}) WHERE r.revisionCreatedAt IS NULL SET r.revisionCreatedAt=$stamp",
        owner=OWNER_P7,
        stamp=stamp,
    ).consume()
    if not exclude_schema:
        tx.run(
            "MATCH (s:GraphSchema {owner:$owner}) WHERE s.publishedAt IS NULL SET s.publishedAt=$stamp",
            owner=OWNER_P7,
            stamp=stamp,
        ).consume()
    return stamp


def _write_edges_batched(tx, plan, check, *, exclude_schema_edges=False):
    for kind in RELATIONSHIPS_P7:
        rows = [
            e
            for e in plan["relationships"]
            if e["type"] == kind and not (exclude_schema_edges and e["source"] == DEMOGRAPHIC_SCHEMA_ID)
        ]
        for start in range(0, len(rows), 128):
            check()
            tx.run(
                f"UNWIND $rows AS row MATCH (a:TemporalEntity {{id:row.source}}),(b:TemporalEntity {{id:row.target}}) "
                f"MERGE (a)-[r:{kind} {{id:row.id}}]->(b) ON CREATE SET r.owner=$owner",
                rows=rows[start : start + 128],
                owner=OWNER_P7,
            ).consume()


class RehearsalRollback(Exception):
    pass


def ingest(config_path, *, apply=False, publish=False, plan=None, check=lambda: None, rehearsal=False, _failure=None, home=LOCAL_P7):
    config = target(config_path)
    if (rehearsal or _failure is not None) and config["role"] not in ("cade-test", "cade-rehearsal", "temporal-test"):
        raise ValueError("Rehearsal and failure injection require isolated test/rehearsal roles")
    plan = validate_demographic_plan(plan) if plan is not None else build_demographic_plan()
    if config["role"] == "primary" and any(n["properties"].get("sourceAuthority") == "synthetic-test-only" for n in plan["nodes"]):
        raise ValueError("Synthetic demographic evidence is prohibited in primary")
    if publish and not apply:
        raise ValueError("Publication requires explicit apply=True")

    with connect(config) as driver, driver.session(database="neo4j") as session:
        verify_identity(session, config)
        before = session.execute_read(lambda tx: compare_demographic(tx, plan, allow_partial=True, allow_publish=publish))
        summary = {
            "mode": "apply" if apply else "dry-run",
            "writes": False,
            "role": config["role"],
            "planSha256": plan["planSha256"],
            "demographicRevisionId": plan["demographicRevisionId"],
            "before": before,
        }
        if not apply:
            return summary
        if before["complete"]:
            ensure_schema_p7(session)
            save_plan(plan, home)
            summary.update(idempotent=True, after=before)
            return summary
        ensure_schema_p7(session)

        # Stage non-schema nodes & edges in bounded 128-row transactions (resumable, never exposing partial schema).
        if not rehearsal:
            for label in LABELS_P7:
                if label == "GraphSchema":
                    continue
                rows = [n["properties"] for n in plan["nodes"] if n["label"] == label]
                for start in range(0, len(rows), 128):
                    check()
                    stamp = datetime.now(timezone.utc).isoformat()
                    def write_node_chunk(tx, batch=rows[start : start + 128], lbl=label, st=stamp):
                        tx.run(
                            f"UNWIND $rows AS row MERGE (n:TemporalEntity:{lbl} {{id:row.id}}) ON CREATE SET n += row, n.ingestedAt=$stamp",
                            rows=batch,
                            stamp=st,
                        ).consume()
                        if lbl == "DatasetRevision":
                            tx.run(
                                "MATCH (r:DatasetRevision {owner:$owner}) WHERE r.revisionCreatedAt IS NULL SET r.revisionCreatedAt=$stamp",
                                owner=OWNER_P7,
                                stamp=st,
                            ).consume()
                    session.execute_write(write_node_chunk)
            for kind in RELATIONSHIPS_P7:
                rows = [e for e in plan["relationships"] if e["type"] == kind and e["source"] != DEMOGRAPHIC_SCHEMA_ID]
                for start in range(0, len(rows), 128):
                    check()
                    def write_edge_chunk(tx, batch=rows[start : start + 128], rel=kind):
                        tx.run(
                            f"UNWIND $rows AS row MATCH (a:TemporalEntity {{id:row.source}}),(b:TemporalEntity {{id:row.target}}) "
                            f"MERGE (a)-[r:{rel} {{id:row.id}}]->(b) ON CREATE SET r.owner=$owner",
                            rows=batch,
                            owner=OWNER_P7,
                        ).consume()
                    session.execute_write(write_edge_chunk)

        if not publish and not rehearsal:
            after = session.execute_read(lambda tx: compare_demographic(tx, plan, allow_partial=True))
            summary.update(writes=True, idempotent=False, stage="candidate-staged", after=after)
            return summary

        @unit_of_work(timeout=120)
        def atomic_publish(tx):
            check()
            if rehearsal:
                _write_nodes_batched(tx, plan, check, exclude_schema=False)
            stamp = datetime.now(timezone.utc).isoformat()
            marker = next(n["properties"] for n in plan["nodes"] if n["properties"]["id"] == DEMOGRAPHIC_SCHEMA_ID)
            tx.run(
                "MERGE (s:TemporalEntity:GraphSchema {id:$id}) "
                "ON CREATE SET s += $props, s.ingestedAt=$stamp, s.publishedAt=$stamp "
                "ON MATCH SET s += $props, s.publishedAt=$stamp",
                id=DEMOGRAPHIC_SCHEMA_ID,
                props=marker,
                stamp=stamp,
            ).consume()
            tx.run(
                "MATCH (s:GraphSchema {id:$id,owner:$owner})-[r:HAS_ACCEPTED_REVISION]->() DELETE r",
                id=DEMOGRAPHIC_SCHEMA_ID,
                owner=OWNER_P7,
            ).consume()
            if rehearsal:
                _write_edges_batched(tx, plan, check, exclude_schema_edges=False)
            else:
                schema_edges = [e for e in plan["relationships"] if e["source"] == DEMOGRAPHIC_SCHEMA_ID]
                for e in schema_edges:
                    tx.run(
                        "MATCH (a:TemporalEntity {id:$src}),(b:TemporalEntity {id:$dst}) "
                        "MERGE (a)-[r:HAS_ACCEPTED_REVISION {id:$id}]->(b) ON CREATE SET r.owner=$owner",
                        src=e["source"],
                        dst=e["target"],
                        id=e["id"],
                        owner=OWNER_P7,
                    ).consume()
            if _failure is not None:
                _failure(tx)
            check()
            result = compare_demographic(tx, plan)
            if rehearsal:
                raise RehearsalRollback()
            return result

        try:
            after = session.execute_write(atomic_publish)
        except RehearsalRollback:
            return {"passed": True, "planSha256": plan["planSha256"], "rolledBack": True}
        save_plan(plan, home)
        summary.update(writes=True, idempotent=False, stage="published", after=after)
        return summary


def cleanup_test(config_path):
    """Delete ONLY Phase 7-owned entities/relationships on isolated test roles."""
    config = read_config(config_path)
    if config["role"] not in ("cade-test", "temporal-test"):
        raise ValueError("Phase 7 cleanup prohibited outside isolated test roles")
    with connect(config) as driver, driver.session(database="neo4j") as session:
        verify_identity(session, config)
        session.execute_write(
            lambda tx: tx.run("MATCH (n:TemporalEntity {owner:$owner}) DETACH DELETE n", owner=OWNER_P7).consume()
        )
    return {"cleaned": True, "role": config["role"]}
