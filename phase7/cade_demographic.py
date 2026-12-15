"""CADE demographic source synchronization integrated with the existing Phase 6 worker & SQLite journal."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests

from phase6.state import LOCAL as CADE_LOCAL, Cancelled, State
from phase7.acquisition import DEFAULT_REGISTRY, STORE, acquire_source, load_local_acquired, load_registry, registry_fingerprint
from phase7.extraction import extract_all
from phase7.graph import LOCAL_P7, accepted_plan, save_plan
from phase7.plan import build_demographic_plan
from phase7.revisions import successor_demographic_plan
from recovery.assets import ROOT, content_hash, sha256


def _now_iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else None


def _classify(err):
    if isinstance(err, Cancelled):
        return "cancelled"
    if isinstance(err, requests.RequestException):
        return "source-unavailable"
    if isinstance(err, (ValueError, KeyError, IndexError)):
        return "invalid-artifact-or-layout"
    return "synchronization-failed"


def demographic_due(state, registry, *, clock=time.time):
    retry = state.get("demoRetryAt")
    if retry is not None:
        return clock() >= retry
    last_check = state.get("demoLastCheck")
    if last_check is None:
        return True
    return (clock() - last_check) >= registry["revisionSeconds"]


def check_demographic_sources(
    state=None,
    *,
    config_path=None,
    registry_path=DEFAULT_REGISTRY,
    session=None,
    clock=time.time,
    force=False,
    _test_entries=None,
    _test_bundle=None,
):
    """Run one demographic discovery & revision check inside the shared CADE journal."""
    state = state or State(CADE_LOCAL)
    config_path = Path(config_path or (ROOT / ".recovery-local/primary.local.json"))
    registry = load_registry(registry_path)
    if not force and not demographic_due(state, registry, clock=clock):
        return {"outcome": "not-due", "writes": False}

    allowed = frozenset(registry["allowedHosts"])
    state.put("demoLastAttempt", clock())
    try:
        entries = []
        if _test_entries is not None:
            entries = _test_entries
        else:
            for src in registry["sources"]:
                state.check_cancelled()
                prev = next((r for r in state.rows("sources") if r["id"] == f"demo:{src['id']}"), {})
                full_due = (clock() - prev.get("lastFullContentCheck", 0)) >= registry["revisionSeconds"]
                res = acquire_source(
                    src,
                    session=session,
                    store=STORE,
                    conditional=None if full_due else prev.get("artifact"),
                    allowed_hosts=allowed,
                )
                if urlsplit(res.get("finalUrl", src["url"])).hostname not in allowed:
                    raise ValueError("Redirected demographic host requires registry review")
                status = "unchanged" if prev.get("artifact", {}).get("sha256") == res["sha256"] else "acquired"
                state.save(
                    "sources",
                    f"demo:{src['id']}",
                    {
                        "id": f"demo:{src['id']}",
                        "artifact": res,
                        "lastAttempt": clock(),
                        "lastSuccess": clock(),
                        "status": status,
                        "attempts": 0,
                        "nextRetry": None,
                        "lastFullContentCheck": prev.get("lastFullContentCheck", 0) if res.get("unchangedHTTP") else clock(),
                    },
                )
                state.event("demographic-source-checked", source=src["id"], outcome=status, bytes=res["bytes"])
                entries.append(res)

        bundle = _test_bundle if _test_bundle is not None else extract_all(persist=False, entries=entries, store=STORE)
        bundle_hash = content_hash(bundle)
        baseline_norm = ROOT / "phase7/manifests/normalized.json"
        base_plan = accepted_plan(config_path, LOCAL_P7)
        now_ts = clock()
        state.put("demoLastCheck", now_ts)
        state.put("demoLastSuccessfulCheck", now_ts)
        state.put("demoLastFailure", None)
        state.put("demoRetryAt", None)
        state.put("demoFailureAttempts", 0)

        if base_plan is not None and base_plan.get("sourceHashes") == {e["id"]: e["sha256"] for e in entries}:
            state.put("demoStatus", "unchanged")
            state.event("demographic-unchanged", writes=False, revision=base_plan["demographicRevisionId"])
            return {"outcome": "unchanged", "writes": False, "demographicRevisionId": base_plan["demographicRevisionId"]}

        if baseline_norm.exists():
            prev_hash = json.loads(baseline_norm.read_text(encoding="utf-8")).get("contentSha256")
            if prev_hash == bundle_hash and base_plan is not None:
                state.put("demoStatus", "formatting-only-change")
                state.event("demographic-formatting-only-change", writes=False, revision=base_plan["demographicRevisionId"])
                return {"outcome": "formatting-only-change", "writes": False, "demographicRevisionId": base_plan["demographicRevisionId"]}

        # A changed or new demographic artifact ALWAYS requires explicit owner review before primary publication.
        reg_fp = registry_fingerprint(registry)
        review_reasons = ["demographic-source-or-methodology-update-requires-owner-review"]
        if base_plan is None:
            candidate_plan = build_demographic_plan(bundle=bundle, entries=entries, store=STORE)
        else:
            candidate_plan = build_demographic_plan(bundle=bundle, entries=entries, store=STORE)
            if base_plan.get("sourceHashes") != candidate_plan.get("sourceHashes"):
                review_reasons.append("accepted-demographic-reference-values-or-artifacts-changed")
        digest = candidate_plan["planSha256"]
        plan_path = save_plan(candidate_plan, LOCAL_P7)
        state.save(
            "candidates",
            digest,
            {
                "hash": digest,
                "kind": "demographic-projection",
                "revision": candidate_plan["demographicRevisionId"],
                "baseHash": base_plan["planSha256"] if base_plan else None,
                "path": str(plan_path),
                "registryHash": reg_fp,
                "created": now_ts,
                "status": "awaiting-review",
                "approval": None,
                "policy": {"reviewReasons": review_reasons, "automaticPublicationPermitted": False},
            },
        )
        state.put("demoStatus", "awaiting-review")
        state.event("demographic-candidate-created", hash=digest, reviewReasons=review_reasons)
        return {"outcome": "awaiting-review", "candidateHash": digest, "writes": False, "reviewReasons": review_reasons}
    except Exception as err:
        attempts = state.get("demoFailureAttempts", 0) + 1
        kind = _classify(err)
        if kind == "invalid-artifact-or-layout":
            qhash = content_hash({"kind": "invalid-demographic-source", "registry": registry_fingerprint(registry), "time": clock()})
            state.save(
                "candidates",
                qhash,
                {
                    "hash": qhash,
                    "kind": "invalid-demographic-source",
                    "status": "quarantined",
                    "created": clock(),
                    "policy": {"reviewReasons": ["demographic-layout-or-validation-failed"]},
                },
            )
        state.put("demoLastFailure", kind)
        state.put("demoStatus", kind)
        state.put("demoFailureAttempts", attempts)
        state.put("demoRetryAt", clock() + min(86400, 60 * 2 ** min(attempts, 10)) if attempts <= 5 else None)
        state.event("demographic-sync-failed", classification=kind, errorType=type(err).__name__)
        raise


def demographic_status(home=CADE_LOCAL):
    path = Path(home) / "cade.sqlite3"
    defaults = {
        "state": "not-checked",
        "cadenceSeconds": 604800,
        "automaticPublicationEnabled": False,
        "lastAttemptedCheck": None,
        "lastSuccessfulCheck": None,
        "nextScheduledCheck": None,
        "lastFailureClassification": None,
        "pendingDemographicReviewCount": 0,
        "sources": [],
    }
    if not path.exists():
        return defaults
    try:
        state = State(home)
        reg = load_registry(DEFAULT_REGISTRY)
        demo_sources = [r for r in state.rows("sources") if str(r.get("id", "")).startswith("demo:")]
        pending = sum(
            1
            for r in state.rows("candidates")
            if r.get("kind") in ("demographic-projection", "invalid-demographic-source")
            and r.get("status") in ("awaiting-review", "quarantined")
        )
        last_ok = state.get("demoLastSuccessfulCheck")
        next_due = state.get("demoRetryAt") or ((last_ok + reg["revisionSeconds"]) if last_ok else None)
        paused = not state.get("schedulingEnabled", False) or state.get("emergencyStop", False)
        defaults.update(
            state="automation-disabled" if paused else (state.get("demoStatus") or "not-checked"),
            cadenceSeconds=reg["revisionSeconds"],
            automaticPublicationEnabled=False,
            lastAttemptedCheck=_now_iso(state.get("demoLastAttempt")),
            lastSuccessfulCheck=_now_iso(last_ok),
            nextScheduledCheck=_now_iso(next_due) if not paused else None,
            lastFailureClassification=state.get("demoLastFailure"),
            pendingDemographicReviewCount=pending,
            sources=[{"id": r["id"].removeprefix("demo:"), "status": r.get("status")} for r in demo_sources],
        )
    except Exception:
        defaults["state"] = "synchronization-failed"
    return defaults
