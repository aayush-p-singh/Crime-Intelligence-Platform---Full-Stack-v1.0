"""Fresh isolated restore destinations and Phase 4 backup manifests; no overwrite option."""
import json
from pathlib import Path
from recovery.assets import ROOT, write_json
from recovery.backup import verify_archive, native_dump
from recovery.local_neo4j import prepare,start,stop,admin,config_for_role,PORTS
from recovery.graph import read_config,SERVER_VERSION
from phase4.schema import SCHEMA_VERSION,MIGRATION_VERSION


def restore_fresh(role,archive,manifest):
    if role not in ('staging','temporal-test','temporal-restore','phase5-restore','phase5-logical','cade-test','cade-rehearsal','cade-restore','cade-logical','phase7-restore','phase7-logical'):raise ValueError('Only dedicated isolated restore roles are allowed')
    archive,manifest=Path(archive).resolve(),Path(manifest).resolve()
    if not archive.is_relative_to((ROOT/'.recovery-local/backups').resolve()):raise ValueError('Dump must be in the ignored local backup directory')
    metadata=verify_archive(archive,manifest)
    if metadata['kind']!='native-offline-dump' or metadata['neo4j_version']!=SERVER_VERSION:raise ValueError('Unexpected native dump kind/version')
    prepare(role)
    _,config,home=config_for_role(role)
    if config['database_id'] is not None or (home/'data/databases/neo4j').exists():raise ValueError('Restore destination is not fresh')
    admin(home,['database','load','neo4j',f'--from-path={archive.parent}'])
    result=start(role)
    return {'role':role,'sourceSha256':metadata['sha256'],'restoredOffline':True,'started':result['running']}


def backup(role,*,stage):
    from phase4.graph import verify,verify_compatible
    if stage not in ('pre','post') or role not in ('primary','staging','temporal-test'):raise ValueError('Invalid backup role/stage')
    path=ROOT/f'.recovery-local/{role}.local.json'
    graph=verify(path) if stage=='post' else verify_compatible(path)
    if stage=='pre' and graph.get('readerAvailable')!='legacy':raise ValueError('Phase 4 pre-backup requires the unchanged flat baseline; original pre-migration evidence must not be replaced')
    stop(role)
    try:result=native_dump(path,admin)
    finally:start(role)
    metadata={'formatVersion':1,'phase':4,'neo4jVersion':SERVER_VERSION,'database':'neo4j','graphSchemaVersion':SCHEMA_VERSION if stage=='post' else 0,'migrationVersion':MIGRATION_VERSION if stage=='post' else None,'stage':stage,'graph':graph,**result}
    write_json((ROOT/result['archive']).parent/'phase4-manifest.json',metadata)
    write_json(ROOT/f'phase4/evidence/{stage}-migration-backup.json',metadata)
    return metadata


def rollback_isolated(config_path,*,test_plan=None):
    from phase4.graph import verify,checked_plan,legacy_integrity
    from recovery.graph import connect,verify_identity
    config=read_config(config_path)
    if config['role'] not in ('staging','temporal-test'):raise ValueError('Graph cleanup is restricted to verified isolated staging/test roles; primary rollback uses reader switching/backups')
    plan=checked_plan(config,test_plan)
    before=verify(config_path,_test_plan=test_plan)
    with connect(config) as driver,driver.session(database=config['database']) as session:
        verify_identity(session,config)
        def cleanup(tx):
            # Exact owned IDs were verified above; no unrestricted or State deletion.
            tx.run('MATCH ()-[r]->() WHERE r.owner=$owner AND r.id IN $ids DELETE r',owner=plan['owner'],ids=[r['id'] for r in plan['relationships']]).consume()
            tx.run('MATCH (n:TemporalEntity) WHERE n.owner=$owner AND n.id IN $ids DELETE n',owner=plan['owner'],ids=[n['properties']['id'] for n in plan['nodes']]).consume()
            return legacy_integrity(tx)
        after=session.execute_write(cleanup)
    return {'role':config['role'],'removedOnlyVerifiedManagedNodes':before['managedNodes'],'removedOnlyVerifiedManagedRelationships':before['managedRelationships'],'legacy':after}
