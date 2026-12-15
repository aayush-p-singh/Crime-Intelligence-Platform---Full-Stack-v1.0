"""Phase 7 demographic rehearsal, offline backup, publication, rollback, and reconstruction."""
import json
import time
from pathlib import Path

from phase4.operations import restore_fresh
from phase6.operations import backup as phase6_backup
from phase6.graph import accepted_plan as accepted_crime_plan
from phase6.state import LOCAL as CADE_LOCAL, State
from phase7.acquisition import acquire_all, load_local_acquired
from phase7.extraction import extract_all
from phase7.graph import LOCAL_P7, accepted_plan, ingest, load_plan, save_plan, target, verify
from phase7.plan import build_demographic_plan, validate_demographic_plan
from phase7.revisions import rollback_demographic_plan
from recovery.assets import ROOT, write_json
from recovery.backup import verify_archive
from recovery.graph import connect, read_config, verify_identity
from recovery.local_neo4j import config_for_role, prepare, start, stop


def rehearse_demographic(plan, *, rehearsal_path=None, home=LOCAL_P7):
    rehearsal_path = Path(rehearsal_path or (ROOT / ".recovery-local/cade-rehearsal.local.json"))
    if rehearsal_path.resolve() != (ROOT / ".recovery-local/cade-rehearsal.local.json").resolve():
        raise ValueError("Dedicated enrolled rehearsal target required")
    if not rehearsal_path.exists():
        prepare("cade-rehearsal")
    _, config, _ = config_for_role("cade-rehearsal")
    runtime_path = Path(config["home"]) / "runtime.json"
    runtime = json.loads(runtime_path.read_text(encoding="utf-8")) if runtime_path.exists() else {}
    started = not runtime.get("running", False)
    if started:
        start("cade-rehearsal")
    try:
        config = target(rehearsal_path)
        with connect(config) as driver, driver.session(database="neo4j") as session:
            marker = session.run("MATCH (s:GraphSchema) RETURN count(s) AS n").single()["n"]
            states = session.run("MATCH (s:State) RETURN count(s) AS n").single()["n"]
        if not marker:
            from recovery.graph import run_loader
            from phase6.graph import bootstrap as bootstrap_crime
            if states == 0:
                run_loader(ROOT / "recovery/artifacts/historical-recovery.json", rehearsal_path, apply=True)
            bootstrap_crime(rehearsal_path, accepted_crime_plan(ROOT / ".recovery-local/primary.local.json"), home=CADE_LOCAL)
        return ingest(rehearsal_path, apply=True, publish=True, plan=plan, rehearsal=True, home=home)
    finally:
        if started:
            stop("cade-rehearsal")


def backup_before_demographic(config_path, *, state=None):
    state = state or State(CADE_LOCAL)
    base = accepted_crime_plan(config_path, state.home)
    return phase6_backup(state, config_path, base)


def publish_demographic(config_path, plan=None, *, allow_primary=False, backup_record=None, home=LOCAL_P7):
    config = target(config_path)
    plan = validate_demographic_plan(plan) if plan is not None else build_demographic_plan()
    if config["role"] == "primary":
        if not allow_primary:
            raise ValueError("Primary demographic publication requires explicit owner authorization")
        if not backup_record:
            raise ValueError("Primary demographic publication requires a verified fresh backup record")
        verify_archive(ROOT / backup_record["archive"], ROOT / backup_record["manifest"])
    rehearsal = rehearse_demographic(plan, home=home)
    if not rehearsal.get("passed") or not rehearsal.get("rolledBack"):
        raise ValueError("Demographic rehearsal prerequisite failed")
    save_plan(plan, home)
    return ingest(config_path, apply=True, publish=True, plan=plan, home=home)


def rollback_demographic(config_path, target_revision, *, allow_primary=False, backup_record=None, home=LOCAL_P7):
    base = accepted_plan(config_path, home)
    if not base:
        raise ValueError("No accepted demographic snapshot to roll back")
    if base["demographicRevisionId"] == target_revision:
        return {"writes": False, "idempotent": True, "demographicRevisionId": target_revision}
    plan = rollback_demographic_plan(base, target_revision)
    return publish_demographic(config_path, plan, allow_primary=allow_primary, backup_record=backup_record, home=home)


def reconstruct_demographic(config_path, plan=None, *, home=LOCAL_P7):
    config = target(config_path)
    if config["role"] not in ("cade-test", "cade-logical", "cade-rehearsal", "phase7-logical"):
        raise ValueError("Demographic logical reconstruction requires an isolated destination")
    plan = validate_demographic_plan(plan) if plan is not None else build_demographic_plan()
    return ingest(config_path, apply=True, publish=True, plan=plan, home=home)
