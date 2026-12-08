"""Local explicit CLI: file-only dry-run by default; no remote or paid service operations."""
import argparse
import json
import logging
import sys
from pathlib import Path
from phase4.plan import export_plan
from phase4.graph import migrate,verify,verify_compatible


def main():
    p=argparse.ArgumentParser(description='Crime-Intel temporal statistical graph')
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('generate')
    for command in ('migrate','verify','verify-compatible'):
        q=sub.add_parser(command);q.add_argument('--config',type=Path,required=command!='migrate')
        if command=='verify-compatible':q.add_argument('--reader',choices=['legacy','temporal'])
        if command=='migrate':
            q.add_argument('--apply',action='store_true')
            q.add_argument('--plan',type=Path)
    for command in ('prepare','start','stop'):
        q=sub.add_parser(command);q.add_argument('--role',choices=['staging','temporal-test','temporal-restore'],required=True)
    q=sub.add_parser('restore-native');q.add_argument('--role',choices=['staging','temporal-test','temporal-restore'],required=True);q.add_argument('--archive',type=Path,required=True);q.add_argument('--manifest',type=Path,required=True)
    q=sub.add_parser('backup-native');q.add_argument('--role',choices=['primary','staging','temporal-test'],required=True);q.add_argument('--stage',choices=['pre','post'],required=True)
    args=p.parse_args();logging.getLogger('neo4j').setLevel(logging.CRITICAL)
    if args.command=='generate':result=export_plan()
    elif args.command=='migrate':result=migrate(args.config,apply=args.apply,plan_path=args.plan)
    elif args.command=='verify':result=verify(args.config)
    elif args.command=='verify-compatible':result=verify_compatible(args.config,reader_mode=args.reader)
    elif args.command=='restore-native':
        from phase4.operations import restore_fresh
        result=restore_fresh(args.role,args.archive,args.manifest)
    elif args.command=='backup-native':
        from phase4.operations import backup
        result=backup(args.role,stage=args.stage)
    else:
        from recovery import local_neo4j
        result=getattr(local_neo4j,args.command)(args.role)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        print(json.dumps({'status':'error','type':type(error).__name__,'message':str(error) if isinstance(error,ValueError) else 'Local operation failed; inspect ignored logs'}),file=sys.stderr)
        raise SystemExit(1)
