"""Fail-closed local-only target verification and atomic State reconstruction."""
import json
import math
from pathlib import Path
from urllib.parse import urlsplit
from neo4j import unit_of_work

from recovery.assets import ROOT
from recovery.data import TOTALS, load_bundle

LOCAL = ROOT / ".recovery-local"
MARKER = "crime-intel-phase2-local"
SERVER_VERSION = "5.26.34"
CONSTRAINT = "crime_intel_recovery_state_name"


def read_config(path):
    path = Path(path).resolve()
    if not path.is_relative_to(LOCAL.resolve()):
        raise ValueError("Recovery credentials must be in the ignored local workspace")
    config = json.loads(path.read_text(encoding="utf-8"))
    validate_target(config)
    return config


def validate_target(config):
    try:
        target = urlsplit(config["uri"])
        home = Path(config["home"]).resolve()
        marker = json.loads((home / "recovery-instance.json").read_text(encoding="utf-8"))
    except (KeyError, ValueError, OSError) as error:
        raise ValueError("Missing or invalid isolated recovery target marker") from error
    if (config.get("environment") != MARKER or target.scheme != "bolt"
            or target.hostname != "127.0.0.1" or target.username or target.password
            or target.path or target.query or target.fragment
            or config.get("database") != "neo4j"
            or not home.is_relative_to((LOCAL / "neo4j").resolve())
            or marker.get("environment") != MARKER
            or marker.get("instance_id") != config.get("instance_id")
            or marker.get("bolt_port") != target.port
            or marker.get("server_version") != SERVER_VERSION
            or config.get("role") not in {"primary", "test", "restore", "staging", "temporal-test", "temporal-restore", "phase5-restore", "phase5-logical", "cade-test", "cade-rehearsal", "cade-restore", "cade-logical", "phase7-restore", "phase7-logical"}
            or marker.get("role") != config.get("role")):
        raise ValueError("Rejected unintended database target")
    if not config.get("database_id") or not config.get("password") or config.get("username") != "neo4j":
        raise ValueError("Recovery instance must be enrolled and authenticated")
    return config


def connect(config):
    from neo4j import GraphDatabase
    validate_target(config)
    return GraphDatabase.driver(
        config["uri"], auth=(config["username"], config["password"]),
        connection_timeout=5, connection_acquisition_timeout=10,
        max_transaction_retry_time=10, max_connection_pool_size=2,
    )


def verify_identity(session, config):
    from neo4j import Query
    identity = session.run(Query("CALL db.info() YIELD id, name RETURN id, name", timeout=10)).single()
    component = session.run(Query("CALL dbms.components() YIELD versions, edition RETURN versions, edition", timeout=10)).single()
    if (identity is None or identity["id"] != config["database_id"] or identity["name"] != config["database"]
            or component is None or component["edition"] != "community"
            or component["versions"] != [SERVER_VERSION]):
        raise ValueError("Database identity/version differs from enrolled recovery instance")


def expected_records(bundle):
    return [{**r, "recoveryContentSha256": bundle["content_sha256"]} for r in bundle["records"]]


@unit_of_work(timeout=20)
def inspect_tx(tx, expected, *, allow_empty=False):
    count = tx.run("MATCH (n) RETURN count(n) AS n").single()["n"]
    relationships = tx.run("MATCH ()-[r]->() RETURN count(r) AS n").single()["n"]
    if relationships or count not in ({0, 36} if allow_empty else {36}):
        raise ValueError("Unexpected nodes or relationships in recovery database")
    rows = [dict(r) for r in tx.run("MATCH (n) RETURN labels(n) AS labels, properties(n) AS properties")]
    if not rows and allow_empty:
        return {"nodes": 0, "relationships": 0, "totals": {k: 0 for k in TOTALS}}
    if any(r["labels"] != ["State"] for r in rows):
        raise ValueError("Unexpected node labels")
    actual = sorted([r["properties"] for r in rows], key=lambda r: r.get("name", ""))
    ordered_expected = sorted(expected, key=lambda r: r["name"])
    if actual != ordered_expected:
        raise ValueError("Existing database conflicts with managed recovery dataset")
    if any(type(stored[key]) is not type(value)
           for stored, wanted in zip(actual, ordered_expected)
           for key, value in wanted.items() if isinstance(value, (int, float))):
        raise ValueError("Stored numeric property type differs from recovery contract")
    for r in actual:
        if any(isinstance(v, float) and not math.isfinite(v) for v in r.values()):
            raise ValueError("Nonfinite stored number")
    return {"nodes": count, "relationships": relationships,
            "totals": {key: sum(r[key] for r in actual) for key in TOTALS},
            "field_by_field_match": True, "content_sha256": expected[0]["recoveryContentSha256"]}


def verify_constraint(session):
    from neo4j import Query
    constraints = [dict(r) for r in session.run(Query("SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties RETURN name, type, labelsOrTypes, properties", timeout=10))]
    if not any(r["name"] == CONSTRAINT and r["type"] == "UNIQUENESS"
               and r["labelsOrTypes"] == ["State"] and r["properties"] == ["name"] for r in constraints):
        raise ValueError("Required unique State.name constraint missing")


def run_loader(dataset, config_path=None, *, apply=False, _after_write=None):
    bundle = load_bundle(Path(dataset))  # Validate complete input before connection or mutation.
    expected = expected_records(bundle)
    summary = {"mode": "apply" if apply else "dry-run", "dataset_id": bundle["dataset_id"],
               "planned_states": 36, "content_sha256": bundle["content_sha256"], "writes": False}
    if config_path is None:
        if apply:
            raise ValueError("Apply requires explicit enrolled local config")
        summary["target_checked"] = False
        return summary
    config = read_config(config_path)
    with connect(config) as driver, driver.session(database=config["database"]) as session:
        verify_identity(session, config)
        summary["before"] = session.execute_read(inspect_tx, expected, allow_empty=True)
        summary["target_checked"] = True
        if not apply:
            return summary
        # Schema DDL cannot share a data transaction. No data is written by this step.
        from neo4j import Query
        session.run(Query(f"CREATE CONSTRAINT {CONSTRAINT} IF NOT EXISTS FOR (s:State) REQUIRE s.name IS UNIQUE", timeout=15)).consume()
        verify_constraint(session)

        @unit_of_work(timeout=30)
        def import_atomic(tx):
            inspect_tx(tx, expected, allow_empty=True)  # Repeat conflict check inside write transaction.
            tx.run("UNWIND $rows AS row MERGE (s:State {name: row.name}) SET s += row RETURN count(s) AS n", rows=expected).consume()
            if _after_write is not None:
                _after_write(tx)
            return inspect_tx(tx, expected)

        summary["after"] = session.execute_write(import_atomic)
        verify_constraint(session)
        summary["writes"] = True
    return summary


def verify_database(dataset, config_path):
    bundle = load_bundle(Path(dataset))
    config = read_config(config_path)
    with connect(config) as driver, driver.session(database=config["database"]) as session:
        verify_identity(session, config)
        result = session.execute_read(inspect_tx, expected_records(bundle))
        verify_constraint(session)
        result["constraint_verified"] = True
        result["instance_role"] = config["role"]
        return result
