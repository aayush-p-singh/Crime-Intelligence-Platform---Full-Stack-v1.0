"""Community offline backups, explicit maintenance, and immutable publication approvals."""
import json
import time
import zipfile
from pathlib import Path

from recovery.assets import ROOT, sha256, write_json
from recovery.backup import native_dump, verify_archive, timestamp
from recovery.local_neo4j import stop, start, admin
from phase6.graph import verify, target, transact, align_rehearsal
from phase6.revisions import load_plan, save_plan, validate_snapshot


def candidate(state, plan, base, policy, *, artifacts=None, registry_hash=None):
    path=save_plan(state.home,plan)
    digest=plan['planSha256']
    for row in state.rows('candidates'):
        if row['hash']==digest:return row
    row={'hash':digest,'revision':plan['modernRevisionId'],'baseHash':base['planSha256'],
         'baseRevision':base['modernRevisionId'],'path':str(path),'policy':policy,
         'artifacts':artifacts or [],'registryHash':registry_hash,'created':time.time(),
         'status':'awaiting-review' if policy['reviewReasons'] else 'validated','approval':None}
    state.save('candidates',digest,row)
    state.event('candidate-created',hash=digest,status=row['status'])
    return row


def find(state, digest):
    rows=[r for r in state.rows('candidates') if r['hash']==digest]
    if len(rows)!=1:raise ValueError('Unknown exact candidate hash')
    row=rows[0]
    if 'path' not in row:raise ValueError('Discovery/quarantine records are not publishable plans; review the source registry')
    try:load_plan(row['path'],digest)
    except (ValueError,KeyError,json.JSONDecodeError):
        row.update(approval=None,status='quarantined')
        state.save('candidates',digest,row)
        raise ValueError('Candidate changed; approval invalidated') from None
    for artifact in row['artifacts']:
        if sha256(Path(artifact['path']))!=artifact['sha256']:
            row.update(approval=None,status='quarantined')
            state.save('candidates',digest,row)
            raise ValueError('Evidence changed; approval invalidated')
    return row


def review(state, digest, approve):
    discovery=next((r for r in state.rows('candidates') if r['hash']==digest and 'path' not in r),None)
    if discovery:
        if approve:raise ValueError('Approve an exact validated plan after reviewed source registration, never a catalog notice')
        discovery['status']='rejected';state.save('candidates',digest,discovery)
        state.event('owner-rejected',hash=digest)
        return discovery
    row=find(state,digest)
    if row['status'] in ('published','quarantined'):
        raise ValueError('Candidate cannot be approved in its current state')
    row.update(status='validated' if approve else 'rejected',approval=digest if approve else None)
    state.save('candidates',digest,row)
    state.event('owner-approved' if approve else 'owner-rejected',hash=digest)
    return row


def backup(state, config_path, base):
    config=target(config_path)
    state.check_cancelled()
    if config['role']=='primary' and not state.get('maintenanceAllowed',False):
        raise ValueError('Native Community backup needs an explicitly enabled maintenance window')
    verify(config_path,state.home,base)
    stop(config['role'])
    try:
        result=native_dump(config_path,admin)
    finally:
        # Restoring availability takes precedence over a cancellation flag.
        start(config['role'])
    verify_archive(ROOT/result['archive'],ROOT/result['manifest'])
    result.update(baseHash=base['planSha256'],databaseId=config['database_id'],created=time.time())
    from phase6.recovery import package
    result['logicalPackage']=package(state,base)
    state.event('backup-verified',sha256=result['sha256'],baseHash=result['baseHash'])
    return result


def publish(state, digest, config_path, *, rehearsal_path=None, backup_record=None, failure=None):
    row=find(state,digest);plan=load_plan(row['path'],digest)
    validate_snapshot(plan)
    config=target(config_path)
    from phase6.graph import accepted_plan
    base=accepted_plan(config_path,state.home)
    if base['modernRevisionId']==plan['modernRevisionId']:
        verify(config_path,state.home,plan)
        row['status']='published';state.save('candidates',digest,row)
        return {'writes':False,'idempotent':True,'revision':plan['modernRevisionId']}
    if row['status']!='validated' or row['policy']['reviewReasons'] and row['approval']!=digest:
        raise ValueError('Exact immutable candidate approval required')
    if row['baseHash']!=base['planSha256']:
        raise ValueError('Accepted snapshot changed; candidate must be rebased and reapproved')
    state.check_cancelled()
    if config['role']=='primary':
        if not state.get('automaticPublication',False):raise ValueError('Primary publication explicitly disabled')
        if any(n['properties'].get('sourceAuthority')=='synthetic-test-only' for n in plan['nodes']):
            raise ValueError('Synthetic evidence is prohibited in primary')
    if not row.get('rehearsal') or row['rehearsal']['planSha256']!=digest or not row['rehearsal'].get('rolledBack'):
        raise ValueError('Exact isolated rehearsal prerequisite missing')
    record=backup_record or row.get('backup')
    if not record or record.get('baseHash')!=base['planSha256'] or record.get('databaseId')!=config['database_id'] or time.time()-record.get('created',0)>3600:
        raise ValueError('Fresh matching backup prerequisite missing')
    verify_archive(ROOT/record['archive'],ROOT/record['manifest'])
    from phase6.recovery import verify_package
    logical=record.get('logicalPackage')
    if not logical or verify_package(ROOT/logical['archive'],logical['sha256'])['planSha256']!=base['planSha256']:
        raise ValueError('Verified logical recovery eligibility is required')
    state.event('publication-starting',hash=digest,baseRevision=base['modernRevisionId'])
    from phase6.state import LOCAL
    save_plan(LOCAL,plan)  # Durable recovery/readiness plan exists before committing selection.
    result=transact(config_path,base,plan,check=state.check_cancelled,failure=failure)
    verify(config_path,state.home,plan)
    row.update(status='published',published=time.time(),backup=record)
    state.save('candidates',digest,row)
    state.put('lastPublication',row['published'])
    if any(n['label']=='DatasetRevision' and n['properties']['id']==plan['modernRevisionId'] for n in base['nodes']):
        state.put('automaticPublication',False)  # An explicit rollback must not be silently undone.
    else:state.put('lastIngestion',row['published'])
    state.event('publication-verified',hash=digest,revision=plan['modernRevisionId'])
    return result


def rehearse(state, digest, rehearsal_path, base):
    row=find(state,digest);plan=load_plan(row['path'],digest)
    from recovery.local_neo4j import prepare,config_for_role
    if Path(rehearsal_path).resolve()!=(ROOT/'.recovery-local/cade-rehearsal.local.json').resolve():
        raise ValueError('Dedicated enrolled rehearsal path required')
    if not Path(rehearsal_path).exists():prepare('cade-rehearsal')
    _,config,_=config_for_role('cade-rehearsal')
    runtime=json.loads((Path(config['home'])/'runtime.json').read_text()) if (Path(config['home'])/'runtime.json').exists() else {}
    started=not runtime.get('running',False)
    if started:start('cade-rehearsal')
    try:
        config=target(rehearsal_path)
        if config['role']!='cade-rehearsal':raise ValueError('Dedicated rehearsal required')
        from recovery.graph import connect,run_loader
        with connect(config) as driver,driver.session(database='neo4j') as session:
            marker=session.run('MATCH (s:GraphSchema) RETURN count(s) AS n').single()['n']
            states=session.run('MATCH (s:State) RETURN count(s) AS n').single()['n']
        if not marker:
            if states==0:run_loader(ROOT/'recovery/artifacts/historical-recovery.json',rehearsal_path,apply=True)
            from phase6.graph import bootstrap
            bootstrap(rehearsal_path,base,home=state.home)
        align_rehearsal(rehearsal_path,base,home=state.home)
        row['rehearsal']=transact(rehearsal_path,base,plan,check=state.check_cancelled,rehearsal=True)
        state.save('candidates',digest,row)
        return row['rehearsal']
    finally:
        if started:stop('cade-rehearsal')


def rollback(state, config_path, revision, *, backup_record=None):
    """Retain all observations; switch only the official selection, with a fresh backup."""
    from phase6.graph import accepted_plan
    from phase6.revisions import seal
    from phase4.plan import edge
    from phase5.plan import MODERN_SCHEMA
    import copy
    base=accepted_plan(config_path,state.home)
    if not any(n['label']=='DatasetRevision' and n['properties']['id']==revision for n in base['nodes']):
        raise ValueError('Rollback target is not a retained revision')
    if revision==base['modernRevisionId']:return {'writes':False}
    plan=copy.deepcopy(base)
    plan['modernRevisionId']=revision
    marker=next(n['properties'] for n in plan['nodes'] if n['properties']['id']==MODERN_SCHEMA)
    marker.update(activeRevisionId=revision,publicationSequence=marker['publicationSequence']+1,migrationVersion='cade-v1')
    plan['relationships']=[e for e in plan['relationships'] if not(e['source']==MODERN_SCHEMA and e['type']=='HAS_ACCEPTED_REVISION')]
    plan['relationships'].append(edge('HAS_ACCEPTED_REVISION',MODERN_SCHEMA,revision))
    seal(plan)
    # The same revision can select a retained snapshot with a later cumulative graph.
    # Use a separate immutable history plan, then update the selection-plan pointer after commit.
    row=candidate(state,plan,base,{'reviewReasons':['explicit-owner-rollback'],'synthetic':False})
    review(state,row['hash'],True)
    return row
