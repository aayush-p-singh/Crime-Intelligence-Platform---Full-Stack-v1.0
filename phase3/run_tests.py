"""Run all preserved and application regression tests without external providers."""
import json
import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    for key in list(os.environ):
        if key.startswith(("NEO4J_", "SARVAM_", "GNANI_", "VITE_", "SUPABASE_", "CIP_")):
            os.environ.pop(key)
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    import dotenv
    dotenv.load_dotenv = lambda *args, **kwargs: False
    original = socket.socket.connect
    original_ex = socket.socket.connect_ex
    def guard(function):
        def allowed(sock, address):
            if not isinstance(address, tuple) or address[0] not in {"127.0.0.1", "::1"}:
                raise RuntimeError("External network blocked in Phase 3 tests")
            return function(sock, address)
        return allowed
    socket.socket.connect = guard(original)
    socket.socket.connect_ex = guard(original_ex)
    sys.path.insert(0, str(ROOT / "crime-intelligence-platform"))
    import pytest
    class Capture:
        collected = 0
        def __init__(self): self.results = []
        def pytest_collection_finish(self, session): self.collected = len(session.items)
        def pytest_runtest_logreport(self, report):
            if report.when == "call" or report.when == "setup" and report.outcome != "passed":
                self.results.append({"test": report.nodeid, "outcome": report.outcome, "seconds": round(report.duration, 4),
                                     "reason": str(report.longrepr[2]) if report.skipped else None})
    capture = Capture()
    logs = ROOT / ".recovery-local/phase3-evidence"
    logs.mkdir(exist_ok=True)
    result = pytest.main(["recovery/tests", "crime-intelligence-platform/tests/executive_briefing", "phase3/tests", "-q", "-p", "no:cacheprovider", f"--junitxml={logs/'backend.xml'}"], plugins=[capture])
    summary = {"collected": capture.collected, **{outcome:sum(r["outcome"] == outcome for r in capture.results) for outcome in ("passed","failed","skipped")},
               "exitCode": int(result), "externalNetworkBlocked": True, "dotenvDisabled": True, "results": capture.results}
    (ROOT / "phase3/evidence/backend-tests.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    return int(result)


if __name__ == "__main__": raise SystemExit(main())
