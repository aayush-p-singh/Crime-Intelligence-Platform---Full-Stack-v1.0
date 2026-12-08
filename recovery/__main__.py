import argparse
import json
import logging
import sys
from pathlib import Path

from recovery.assets import ARTIFACTS, BASELINE, BASELINE_HEAD, ROOT, sha256, verify_originals, write_json


def main():
    parser = argparse.ArgumentParser(description="Crime-Intel Phase 2 isolated recovery")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("generate", help="Generate deterministic recovery artifacts; never connects to a database")
    sub.add_parser("assets", help="Verify all six protected original hashes")
    for command in ("load", "verify"):
        p = sub.add_parser(command)
        p.add_argument("--dataset", type=Path, default=ARTIFACTS / "historical-recovery.json")
        p.add_argument("--config", type=Path, required=command == "verify")
        if command == "load":
            p.add_argument("--apply", action="store_true", help="Explicit atomic write; default is dry-run")
    for command in ("prepare", "start", "stop", "backup-native"):
        p = sub.add_parser(command)
        p.add_argument("--role", choices=["primary", "test", "restore"], required=True)
    p = sub.add_parser("restore-native")
    p.add_argument("--archive", required=True, type=Path)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--role", choices=["restore"], default="restore")
    sub.add_parser("backup-logical")
    args = parser.parse_args()
    logging.getLogger("neo4j").setLevel(logging.CRITICAL)  # Exceptions never echo connection/config values.
    if args.command == "assets":
        result = {"original_assets_unchanged": True, "sha256": verify_originals()}
    elif args.command == "generate":
        from recovery.data import generate
        bundle = generate()
        hashes = verify_originals()
        write_json(ARTIFACTS / "original-checksums.json", hashes)
        outputs = {p.name: sha256(p) for p in ARTIFACTS.iterdir() if p.is_file() and p.name not in {"recovery-manifest.json", "implementation-results.json", "test-results.json", "backup-results.json"}}
        tooling = {p.relative_to(ROOT).as_posix(): sha256(p) for p in (ROOT / "recovery").rglob("*")
                   if p.is_file() and not any(part in {"artifacts", "logs", "__pycache__", ".pytest_cache"} for part in p.relative_to(ROOT / "recovery").parts)
                   and ".local." not in p.name}
        write_json(ARTIFACTS / "recovery-manifest.json", {"phase": 2, "baseline_head": BASELINE_HEAD,
                   "branch": "recovery/crime-intel-v2-phase2", "sources": hashes,
                   "content_sha256": bundle["content_sha256"], "outputs": outputs, "tooling_sha256": tooling,
                   "guarded_original_importer_sha256": sha256(ROOT / "crime-intelligence-platform/graph/import_data.py"),
                   "reconstruction_is_not_exact_deleted_database_restore": True,
                   "independently_officially_verified": False})
        result = {"generated_records": 36, "content_sha256": bundle["content_sha256"], "original_assets_unchanged": True}
    elif args.command in {"load", "verify"}:
        from recovery.graph import run_loader, verify_database
        result = (run_loader(args.dataset, args.config, apply=args.apply) if args.command == "load"
                  else verify_database(args.dataset, args.config))
    elif args.command in {"prepare", "start", "stop"}:
        from recovery import local_neo4j
        result = getattr(local_neo4j, args.command)(args.role)
    elif args.command == "backup-native":
        from recovery.backup import native_dump
        from recovery.local_neo4j import admin
        result = native_dump(ROOT / ".recovery-local" / f"{args.role}.local.json", admin)
    elif args.command == "restore-native":
        from recovery.backup import verify_archive
        from recovery.local_neo4j import admin, config_for_role
        metadata = verify_archive(args.archive, args.manifest)
        _, config, home = config_for_role(args.role)
        if metadata["kind"] != "native-offline-dump" or metadata["neo4j_version"] != "5.26.34":
            raise ValueError("Unsupported dump version")
        if config["database_id"] is not None or (home / "data" / "databases" / "neo4j").exists():
            raise ValueError("Restore requires a fresh unused restore destination")
        admin(home, ["database", "load", "neo4j", f"--from-path={args.archive.resolve().parent}"])
        result = {"restored_offline": True, "role": "restore", "source_sha256": metadata["sha256"]}
    elif args.command == "backup-logical":
        from recovery.backup import logical_package
        result = logical_package()
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        # Structured, safe error: no driver exception strings, credentials or connection strings.
        print(json.dumps({"status": "error", "type": type(error).__name__,
                          "message": str(error) if isinstance(error, (ValueError, RuntimeError, TimeoutError)) else "Operation failed; inspect the isolated logs"}), file=sys.stderr)
        raise SystemExit(1)
