"""Run recovery + retained briefing tests without dotenv or external network access."""
import json
import os
import socket
import sys
from pathlib import Path

from recovery.assets import ROOT, write_json


def main():
    for key in list(os.environ):
        if key.startswith(("NEO4J_", "SARVAM_", "GNANI_", "VITE_", "SUPABASE_")):
            del os.environ[key]
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    import dotenv
    dotenv.load_dotenv = lambda *args, **kwargs: False
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex

    def guard(function):
        def guarded(sock, address):
            if not isinstance(address, tuple) or address[0] not in {"127.0.0.1", "::1"}:
                raise RuntimeError("External network disabled for Phase 2 tests")
            return function(sock, address)
        return guarded
    socket.socket.connect = guard(original_connect)
    socket.socket.connect_ex = guard(original_connect_ex)
    sys.path.insert(0, str(ROOT / "crime-intelligence-platform"))
    import pytest

    class Results:
        def __init__(self):
            self.collected = 0
            self.results = []

        def pytest_collection_finish(self, session):
            self.collected = len(session.items)

        def pytest_runtest_logreport(self, report):
            if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
                self.results.append({"test": report.nodeid, "outcome": report.outcome,
                                     "duration_seconds": round(report.duration, 4),
                                     "skip_reason": str(report.longrepr[2]) if report.skipped else None})

    result = Results()
    log_dir = ROOT / "recovery" / "logs"
    log_dir.mkdir(exist_ok=True)
    code = pytest.main(["recovery/tests", "crime-intelligence-platform/tests/executive_briefing", "-q",
                        "-p", "no:cacheprovider", f"--junitxml={log_dir / 'pytest.xml'}"], plugins=[result])
    counts = {key: sum(r["outcome"] == key for r in result.results) for key in ("passed", "failed", "skipped")}
    write_json(ROOT / "recovery/artifacts/test-results.json", {"collected": result.collected,
               **counts, "exit_code": int(code), "external_network_blocked": True,
               "dotenv_disabled": True, "results": result.results})
    return int(code)


if __name__ == "__main__":
    raise SystemExit(main())
