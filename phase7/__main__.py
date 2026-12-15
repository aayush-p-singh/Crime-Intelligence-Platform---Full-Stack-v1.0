"""CLI operations for Phase 7 Live Population Intelligence Engine."""
import argparse
import json
import sys
from pathlib import Path

from phase7.acquisition import acquire_all, load_local_acquired
from phase7.cade_demographic import check_demographic_sources, demographic_status
from phase7.extraction import extract_all
from phase7.graph import ingest, verify
from phase7.model import estimate_population
from phase7.operations import backup_before_demographic, publish_demographic, reconstruct_demographic, rehearse_demographic, rollback_demographic
from phase7.plan import build_demographic_plan
from recovery.assets import ROOT


def main(argv=None):
    parser = argparse.ArgumentParser(prog="phase7")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("acquire")
    sub.add_parser("extract")
    sub.add_parser("plan")
    sub.add_parser("status")
    sub.add_parser("cade-check")

    p_verify = sub.add_parser("verify")
    p_verify.add_argument("--config", default=str(ROOT / ".recovery-local/primary.local.json"))

    p_dry = sub.add_parser("dry-run")
    p_dry.add_argument("--config", default=str(ROOT / ".recovery-local/primary.local.json"))

    p_pub = sub.add_parser("publish")
    p_pub.add_argument("--config", default=str(ROOT / ".recovery-local/primary.local.json"))
    p_pub.add_argument("--allow-primary", action="store_true")
    p_pub.add_argument("--with-backup", action="store_true")

    p_est = sub.add_parser("estimate")
    p_est.add_argument("--scope", default="national")
    p_est.add_argument("--source", default=None)
    p_est.add_argument("--at", default=None)

    p_rb = sub.add_parser("rollback")
    p_rb.add_argument("--config", required=True)
    p_rb.add_argument("--revision", required=True)
    p_rb.add_argument("--allow-primary", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "acquire":
        out = acquire_all()
    elif args.command == "extract":
        out = extract_all(persist=True)
    elif args.command == "plan":
        plan = build_demographic_plan()
        out = {"planSha256": plan["planSha256"], "demographicRevisionId": plan["demographicRevisionId"], "nodes": len(plan["nodes"]), "relationships": len(plan["relationships"])}
    elif args.command == "status":
        out = demographic_status()
    elif args.command == "cade-check":
        out = check_demographic_sources(force=True)
    elif args.command == "verify":
        out = verify(args.config)
    elif args.command == "dry-run":
        out = ingest(args.config, apply=False)
    elif args.command == "publish":
        bkp = backup_before_demographic(args.config) if args.with_backup else None
        out = publish_demographic(args.config, allow_primary=args.allow_primary, backup_record=bkp)
    elif args.command == "estimate":
        bundle = extract_all(persist=False, entries=load_local_acquired())
        src_key = args.source or ("un-wpp-2024-medium" if args.scope.strip().lower() in ("national", "india", "in", "all") else "mohfw-ncp-2020")
        pts = bundle["series"][src_key]["pointsByScope"][args.scope]
        out = estimate_population(pts, at=args.at)
    elif args.command == "rollback":
        out = rollback_demographic(args.config, args.revision, allow_primary=args.allow_primary)
    else:
        raise ValueError("Unknown command")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
