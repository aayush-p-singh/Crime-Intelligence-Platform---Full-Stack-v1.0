"""Capture sanitized actual measurements while primary and restore roles are running."""
import json
import subprocess
import sys
from pathlib import Path

from recovery.assets import ARTIFACTS, BASELINE_HEAD, ROOT, sha256, verify_originals, write_json
from recovery.backup import verify_archive
from recovery.graph import LOCAL, read_config, run_loader, verify_database


def probe(script):
    result = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "recovery" / script)],
                            capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError("Isolated verification probe failed")
    return json.loads(result.stdout)


def main():
    dataset = ARTIFACTS / "historical-recovery.json"
    primary = LOCAL / "primary.local.json"
    restored = LOCAL / "restore.local.json"
    first = run_loader(dataset, primary, apply=True)
    second = run_loader(dataset, primary, apply=True)
    if first["after"] != second["before"] or first["after"] != second["after"]:
        raise RuntimeError("Idempotency measurements differ")
    native_manifests = sorted((LOCAL / "backups").glob("native-primary-*/manifest.json"))
    native_path = native_manifests[-1]
    native_archive = native_path.parent / "neo4j.dump"
    native = verify_archive(native_archive, native_path)
    primary_stats = verify_database(dataset, primary)
    restore_stats = verify_database(dataset, restored)
    if {k: v for k, v in primary_stats.items() if k != "instance_role"} != {k: v for k, v in restore_stats.items() if k != "instance_role"}:
        raise RuntimeError("Restored baseline differs")
    model = probe("model_probe.py")
    environment = probe("environment_probe.py")
    write_json(ARTIFACTS / "model-validation.json", model)
    write_json(ARTIFACTS / "environment-validation.json", environment)
    results = {"phase": 2, "baseline_head": BASELINE_HEAD, "original_assets": verify_originals(),
               "primary": primary_stats, "restored": restore_stats,
               "idempotency": {"first": first, "second": second, "identical": True},
               "native_backup": {**native, "archive": native_archive.relative_to(ROOT).as_posix(),
                                 "manifest": native_path.relative_to(ROOT).as_posix(), "isolated_restore_verified": True},
               "model_validation": "model-validation.json", "environment_validation": "environment-validation.json",
               "application_runtime_verified": False, "public_deployment": False, "ai_provider_calls": 0,
               "original_importer_executed_for_ingestion": False}
    write_json(ARTIFACTS / "implementation-results.json", results)
    print(json.dumps({"primary_states": primary_stats["nodes"], "restored_states": restore_stats["nodes"],
                      "idempotent": True, "native_restore_verified": True, "model_probe_passed": True}))


if __name__ == "__main__":
    main()
