"""Isolated database ingestion, revision/rollback, crime preservation, and CADE demographic tests."""
import copy
import os
from pathlib import Path

import pytest
import requests

from phase4.graph import verify_compatible
from phase6.state import State
from phase7.cade_demographic import check_demographic_sources, demographic_due, demographic_status
from phase7.extraction import extract_all
from phase7.graph import cleanup_test, ingest, verify
from phase7.plan import build_demographic_plan
from phase7.revisions import rollback_demographic_plan, successor_demographic_plan
from recovery.assets import ROOT, content_hash
from recovery.graph import connect, read_config


@pytest.fixture(scope="module")
def demo_test_path():
    path = Path(os.environ["CRIME_INTEL_TEMPORAL_TEST_CONFIG"])
    # Ensure Phase 5 official baseline exists on temporal-test first
    from phase5.graph import ingest as ingest_p5, verify as verify_p5
    try:
        verify_p5(path)
    except Exception:
        ingest_p5(path, apply=True, publish=True)
    yield path
    cleanup_test(path)


def test_dry_run_failure_publish_idempotency_and_preservation(demo_test_path):
    cleanup_test(demo_test_path)
    plan = build_demographic_plan()

    dry = ingest(demo_test_path, apply=False, plan=plan)
    assert dry["writes"] is False and dry["before"]["complete"] is False

    def fail(tx):
        raise RuntimeError("intentional-phase7-publish-failure")

    with pytest.raises(RuntimeError):
        ingest(demo_test_path, apply=True, publish=True, plan=plan, _failure=fail)

    with connect(read_config(demo_test_path)) as driver, driver.session(database="neo4j") as session:
        assert session.run("MATCH (s:GraphSchema {id:'ci:demographic-schema'}) RETURN count(s) AS n").single()["n"] == 0

    pub = ingest(demo_test_path, apply=True, publish=True, plan=plan)
    assert pub["writes"] is True and pub["stage"] == "published"

    repeat = ingest(demo_test_path, apply=True, publish=True, plan=plan)
    assert repeat["writes"] is False and repeat["idempotent"] is True

    # Both Phase 5 crime integrity AND Phase 7 demographic integrity pass together
    compat = verify_compatible(demo_test_path, reader_mode="temporal")
    assert compat["temporal"]["totalNodes"] == 1863
    assert compat["temporal"]["managedRelationships"] == 6564
    assert compat["demographic"]["managedDemographicNodes"] == 2984
    assert compat["demographic"]["managedDemographicRelationships"] == 11799


def test_primary_rejects_synthetic_and_cleanup_prohibited():
    plan = build_demographic_plan()
    synth = copy.deepcopy(plan)
    obs = next(n for n in synth["nodes"] if n["label"] == "PopulationObservation")
    obs["properties"]["sourceAuthority"] = "synthetic-test-only"
    with pytest.raises(ValueError):
        ingest(ROOT / ".recovery-local/primary.local.json", apply=False, plan=synth)
    with pytest.raises(ValueError):
        cleanup_test(ROOT / ".recovery-local/primary.local.json")


def test_demographic_successor_and_rollback(demo_test_path):
    base = build_demographic_plan()
    ingest(demo_test_path, apply=True, publish=True, plan=base)

    # Create a synthetic revision updating one observation (isolated test only)
    sample = copy.deepcopy(next(n for n in base["nodes"] if n["label"] == "PopulationObservation" and n["properties"]["jurisdictionId"] == "ci:country:IN"))
    sample["properties"]["value"] += 1000
    sample["properties"]["sourceAuthority"] = "synthetic-test-only"
    sample["properties"]["qualityFlags"] = [*sample["properties"]["qualityFlags"], "SYNTHETIC_TEST_ONLY"]
    succ = successor_demographic_plan(base, [sample], [], registry_hash="test-reg", description="Synthetic test revision", synthetic=True)

    res = ingest(demo_test_path, apply=True, publish=True, plan=succ)
    assert res["writes"] is True and res["stage"] == "published"
    assert verify(demo_test_path, plan=succ)["acceptedDemographicRevisionId"] == succ["demographicRevisionId"]

    # Explicit rollback back to base revision retains successor nodes while switching marker
    rb_plan = rollback_demographic_plan(succ, base["demographicRevisionId"])
    rb_res = ingest(demo_test_path, apply=True, publish=True, plan=rb_plan)
    assert rb_res["writes"] is True
    assert verify(demo_test_path, plan=rb_plan)["acceptedDemographicRevisionId"] == base["demographicRevisionId"]


def test_cade_demographic_scheduling_unchanged_changed_and_quarantine(tmp_path, demo_test_path):
    cleanup_test(demo_test_path)
    state = State(tmp_path)
    state.put("schedulingEnabled", True)
    state.put("automaticPublication", False)
    base = build_demographic_plan()
    ingest(demo_test_path, apply=True, publish=True, plan=base)

    from phase7.acquisition import load_local_acquired, load_registry
    reg = load_registry()
    assert demographic_due(state, reg, clock=lambda: 1000) is True

    entries = load_local_acquired()
    bundle = extract_all(persist=False, entries=entries)
    res_unchanged = check_demographic_sources(
        state,
        config_path=demo_test_path,
        clock=lambda: 2000,
        _test_entries=entries,
        _test_bundle=bundle,
    )
    assert res_unchanged["outcome"] == "unchanged" and res_unchanged["writes"] is False
    assert demographic_due(state, reg, clock=lambda: 2100) is False
    assert demographic_due(state, reg, clock=lambda: 2000 + reg["revisionSeconds"] + 1) is True

    # Artifact-only change without statistical difference creates no revision
    fmt_entries = copy.deepcopy(entries)
    fmt_entries[0]["sha256"] = "a" * 64
    res_fmt = check_demographic_sources(
        state,
        config_path=demo_test_path,
        clock=lambda: 650000,
        force=True,
        _test_entries=fmt_entries,
        _test_bundle=bundle,
    )
    assert res_fmt["outcome"] == "formatting-only-change" and res_fmt["writes"] is False

    # Changed demographic projection values create awaiting-review candidate without auto-publishing
    changed_bundle = copy.deepcopy(bundle)
    changed_bundle["series"]["mohfw-ncp-2020"]["pointsByScope"]["national"][-1]["value"] += 1000
    res_changed = check_demographic_sources(
        state,
        config_path=demo_test_path,
        clock=lambda: 700000,
        force=True,
        _test_entries=fmt_entries,
        _test_bundle=changed_bundle,
    )
    assert res_changed["outcome"] == "awaiting-review" and res_changed["writes"] is False
    status_info = demographic_status(tmp_path)
    assert status_info["automaticPublicationEnabled"] is False
    assert status_info["pendingDemographicReviewCount"] >= 1

    # Failed source check is quarantined/classified without corrupting accepted state
    class FailingSession:
        def get(self, *args, **kwargs):
            raise requests.ConnectionError("offline")

    with pytest.raises(requests.ConnectionError):
        check_demographic_sources(state, config_path=demo_test_path, session=FailingSession(), clock=lambda: 800000, force=True)
    assert demographic_status(tmp_path)["lastFailureClassification"] == "source-unavailable"
