"""Explicit manual pipeline commands; default database operations are dry runs."""
import argparse
import json
from recovery.assets import ROOT, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['discover', 'acquire', 'extract', 'plan', 'ingest', 'verify'])
    parser.add_argument('--config')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    if args.command == 'discover':
        from phase5.research import discover
        result = discover()
    elif args.command == 'acquire':
        from phase5.acquisition import acquire_registered
        result = acquire_registered()
    elif args.command == 'extract':
        from phase5.extraction import extract
        extract()
        result = {'normalized': 'owner-local content-addressed inputs; see phase5/manifests/normalized.json'}
    elif args.command == 'plan':
        from phase5.plan import build_plan
        from phase4.plan import counts
        plan = build_plan()
        # Large/publication-restricted data remains owner-local.
        write_json(ROOT / '.recovery-local/phase5/plan.json', plan)
        result = {'planSha256': plan['planSha256'], **counts(plan)}
    else:
        if not args.config:
            parser.error('An explicit enrolled local --config is required')
        from phase5.graph import ingest, verify
        result = verify(args.config) if args.command == 'verify' else ingest(args.config, apply=args.apply, publish=args.publish)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
