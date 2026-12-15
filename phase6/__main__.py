"""Owner-local CADE controls. No network-accessible administrative bypass."""
import argparse
import json
from pathlib import Path

from recovery.assets import ROOT
from phase6.engine import Engine, status, worker
from phase6.state import State, LOCAL
from phase6.registry import DEFAULT
from phase6.operations import review, find, rollback
from phase6.graph import verify, accepted_plan


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['status','discover','dry-run','sync','candidates','approve','reject','publish','history','enable','disable','worker','stop','emergency-stop','resume','verify','rollback','retry'])
    parser.add_argument('--home',type=Path,default=LOCAL)
    parser.add_argument('--config',type=Path,default=ROOT/'.recovery-local/primary.local.json')
    parser.add_argument('--registry',type=Path,default=DEFAULT)
    parser.add_argument('--hash');parser.add_argument('--revision')
    parser.add_argument('--automatic-publication',action='store_true')
    parser.add_argument('--allow-maintenance',action='store_true')
    parser.add_argument('--once',action='store_true')
    parser.add_argument('--force-revision-check',action='store_true')
    args=parser.parse_args();state=State(args.home)
    if args.command=='status':result=status(args.home)
    elif args.command=='history':result=state.history()
    elif args.command=='candidates':
        result=[{k:v for k,v in row.items() if k in ('hash','revision','baseRevision','status','policy','created','approval')} for row in state.rows('candidates')]
    elif args.command in ('enable','disable'):
        enabled=args.command=='enable'
        state.put('schedulingEnabled',enabled)
        state.put('automaticPublication',enabled and args.automatic_publication)
        state.put('maintenanceAllowed',enabled and args.allow_maintenance)
        state.put('cancel',False)
        state.event('owner-scheduling-policy',enabled=enabled,automaticPublication=enabled and args.automatic_publication,maintenance=enabled and args.allow_maintenance)
        result=status(args.home)
    elif args.command in ('stop','emergency-stop','resume'):
        if args.command=='emergency-stop':state.put('emergencyStop',True)
        if args.command=='resume':state.put('emergencyStop',False)
        state.put('cancel',args.command!='resume')
        state.event('owner-'+args.command)
        result=status(args.home)
    elif args.command in ('approve','reject'):
        if not args.hash:parser.error('--hash must be the exact candidate plan hash')
        row=review(state,args.hash,args.command=='approve')
        result={'hash':row['hash'],'status':row['status']}
    elif args.command=='verify':result=verify(args.config,args.home)
    else:
        engine=Engine(state,args.config,args.registry)
        if args.command=='worker':worker(engine,once=args.once);result=status(args.home)
        elif args.command=='publish':
            if not args.hash:parser.error('--hash required')
            result=engine.apply(args.hash)
        elif args.command=='rollback':
            if not args.revision:parser.error('--revision required')
            row=rollback(state,args.config,args.revision)
            result=engine.apply(row['hash']) if row.get('hash') else row
        elif args.command=='retry':
            if not state.get('lastFailure') or not state.get('retryAt'):raise ValueError('No eligible retry')
            result=engine.run('sync' if state.get('automaticPublication',False) else 'dry-run',force_revision=True)
        else:result=engine.run(args.command,force_revision=args.force_revision_check)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    try:main()
    except (ValueError,RuntimeError) as error:
        raise SystemExit(f'CADE refused operation: {error}') from None
