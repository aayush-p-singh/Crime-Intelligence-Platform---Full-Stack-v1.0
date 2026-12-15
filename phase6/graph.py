"""Atomic successor selection with exact prior-state checks and isolated rehearsals."""
import copy
from datetime import datetime, timezone
from pathlib import Path

from neo4j import unit_of_work
from recovery.assets import ROOT
from recovery.graph import read_config, connect, verify_identity
from recovery.local_neo4j import config_for_role
from phase4.graph import compare, verify_schema, legacy_integrity, stored_graph
from phase4.plan import counts
from phase4.schema import LABELS, RELATIONSHIPS, DDL, OWNER
from phase5.plan import MODERN_SCHEMA, build_plan
from phase6.revisions import load_plan, save_plan
from phase6.state import LOCAL


def target(path):
    config=read_config(path)
    if config['role'] not in ('primary','cade-test','cade-rehearsal','cade-restore','cade-logical','phase7-restore','phase7-logical') or config_for_role(config['role'])[1]!=config:
        raise ValueError('CADE target enrollment rejected')
    return config


def accepted_plan(config_path, home=LOCAL):
    config=target(config_path)
    with connect(config) as driver,driver.session(database='neo4j') as session:
        verify_identity(session,config)
        marker=session.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) RETURN properties(s) AS p',id=MODERN_SCHEMA,owner=OWNER).single()
        if not marker:raise ValueError('CADE requires an accepted Phase 5 baseline')
        p=marker['p']
    if p['migrationVersion']!='cade-v1':return build_plan()
    suffix=p['activeRevisionId'].split(':')[-1]
    if len(suffix)!=32 or any(c not in '0123456789abcdef' for c in suffix):raise ValueError('Invalid accepted revision identity')
    return load_plan(Path(home)/'plans'/(suffix+f'-{p["publicationSequence"]}.json'))


def verify(config_path, home=LOCAL, plan=None):
    config=target(config_path);plan=plan or accepted_plan(config_path,home)
    with connect(config) as driver,driver.session(database='neo4j') as session:
        verify_identity(session,config)
        result=session.execute_read(lambda tx:compare(tx,plan))
        result.update(schema=verify_schema(session),acceptedRevisionId=plan['modernRevisionId'],planSha256=plan['planSha256'],totalNodes=len(plan['nodes'])+36)
        return result


def write_nodes(tx, plan, check):
    stamp=datetime.now(timezone.utc).isoformat()
    for label in LABELS:
        rows=[n['properties'] for n in plan['nodes'] if n['label']==label]
        for start in range(0,len(rows),256):
            check()
            tx.run(f'UNWIND $rows AS row MERGE (n:TemporalEntity:{label} {{id:row.id}}) ON CREATE SET n += row,n.ingestedAt=$stamp',rows=rows[start:start+256],stamp=stamp).consume()
    tx.run('MATCH (r:DatasetRevision {owner:$owner}) WHERE r.revisionCreatedAt IS NULL SET r.revisionCreatedAt=$stamp',owner=OWNER,stamp=stamp).consume()
    tx.run('MATCH (s:GraphSchema {owner:$owner}) WHERE s.publishedAt IS NULL SET s.publishedAt=$stamp',owner=OWNER,stamp=stamp).consume()
    return stamp


def write_edges(tx, plan, check):
    for kind in RELATIONSHIPS:
        rows=[e for e in plan['relationships'] if e['type']==kind]
        for start in range(0,len(rows),256):
            check()
            tx.run(f'UNWIND $rows AS row MATCH (a:TemporalEntity {{id:row.source}}),(b:TemporalEntity {{id:row.target}}) MERGE (a)-[r:{kind} {{id:row.id}}]->(b) ON CREATE SET r.owner=$owner',rows=rows[start:start+256],owner=OWNER).consume()


class RehearsalRollback(Exception):
    pass


def transact(config_path, base, plan, *, check=lambda:None, rehearsal=False, failure=None):
    config=target(config_path)
    if (rehearsal or failure) and config['role'] not in ('cade-test','cade-rehearsal'):
        raise ValueError('Failure/rehearsal injection must be isolated')
    with connect(config) as driver,driver.session(database='neo4j') as session:
        verify_identity(session,config)
        @unit_of_work(timeout=120)
        def atomic(tx):
            check()
            # Acquire the marker's write lock before checking the accepted predecessor.
            tx.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) SET s.publicationSequence=s.publicationSequence',id=MODERN_SCHEMA,owner=OWNER).consume()
            compare(tx,base)
            stamp=write_nodes(tx,plan,check)
            tx.run('MATCH (s:GraphSchema {id:$id,owner:$owner})-[r:HAS_ACCEPTED_REVISION]->() DELETE r',id=MODERN_SCHEMA,owner=OWNER).consume()
            marker=next(n['properties'] for n in plan['nodes'] if n['properties']['id']==MODERN_SCHEMA)
            tx.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) SET s += $props,s.publishedAt=$stamp',id=MODERN_SCHEMA,owner=OWNER,props=marker,stamp=stamp).consume()
            write_edges(tx,plan,check)
            result=compare(tx,plan)
            if failure:failure(tx)
            check()
            if rehearsal:raise RehearsalRollback()
            return result
        try:
            result=session.execute_write(atomic)
        except RehearsalRollback:
            compare(session,base)
            return {'passed':True,'planSha256':plan['planSha256'],'rolledBack':True}
        return {**result,'writes':True,'acceptedRevisionId':plan['modernRevisionId']}


def bootstrap(config_path, plan, *, home=LOCAL):
    """Logical reconstruction into an EMPTY isolated temporal graph; never primary."""
    config=target(config_path)
    if config['role'] not in ('cade-test','cade-rehearsal','cade-logical','phase7-logical'):
        raise ValueError('Logical reconstruction requires an isolated target')
    with connect(config) as driver,driver.session(database='neo4j') as session:
        verify_identity(session,config);legacy_integrity(session)
        existing=session.run('MATCH (n:TemporalEntity) RETURN count(n) AS n').single()['n']
        if existing:
            partial=compare(session,plan,allow_partial=True)
            if partial['complete']:
                from phase6.schema import ensure
                ensure(config_path)
                save_plan(home,plan);save_plan(LOCAL,plan)
                return verify(config_path,home,plan)
            if session.run('MATCH (s:GraphSchema) RETURN count(s) AS n').single()['n']:
                raise ValueError('Partial reconstruction already has a selection marker')
        for ddl in DDL:session.run(ddl).consume()
        session.run('CALL db.awaitIndexes(30)').consume()
        # Reconstruction is not an application publication. Stage a known exact plan
        # in small transactions, then expose both selection markers atomically last.
        # A crash leaves an unpublished, identity-checked partial copy that can resume.
        for label in LABELS:
            if label=='GraphSchema':continue
            rows=[n['properties'] for n in plan['nodes'] if n['label']==label]
            for offset in range(0,len(rows),128):
                stamp=datetime.now(timezone.utc).isoformat()
                def nodes(tx):
                    tx.run(f'UNWIND $rows AS row MERGE (n:TemporalEntity:{label} {{id:row.id}}) ON CREATE SET n += row,n.ingestedAt=$stamp',rows=rows[offset:offset+128],stamp=stamp).consume()
                    if label=='DatasetRevision':
                        tx.run('MATCH (r:DatasetRevision {owner:$owner}) WHERE r.revisionCreatedAt IS NULL SET r.revisionCreatedAt=$stamp',owner=OWNER,stamp=stamp).consume()
                session.execute_write(nodes)
        marker_ids={n['properties']['id'] for n in plan['nodes'] if n['label']=='GraphSchema'}
        for kind in RELATIONSHIPS:
            rows=[e for e in plan['relationships'] if e['type']==kind and e['source'] not in marker_ids]
            for offset in range(0,len(rows),128):
                def edges(tx):
                    tx.run(f'UNWIND $rows AS row MATCH (a:TemporalEntity {{id:row.source}}),(b:TemporalEntity {{id:row.target}}) MERGE (a)-[r:{kind} {{id:row.id}}]->(b) ON CREATE SET r.owner=$owner',rows=rows[offset:offset+128],owner=OWNER).consume()
                session.execute_write(edges)
        @unit_of_work(timeout=120)
        def atomic(tx):
            markers=[n['properties'] for n in plan['nodes'] if n['label']=='GraphSchema']
            stamp=datetime.now(timezone.utc).isoformat()
            tx.run('UNWIND $rows AS row MERGE (s:TemporalEntity:GraphSchema {id:row.id}) ON CREATE SET s += row,s.ingestedAt=$stamp,s.publishedAt=$stamp',rows=markers,stamp=stamp).consume()
            selected={'relationships':[e for e in plan['relationships'] if e['source'] in {p['id'] for p in markers}]}
            write_edges(tx,selected,lambda:None)
            return compare(tx,plan)
        session.execute_write(atomic)
    save_plan(home,plan)
    save_plan(LOCAL,plan)
    from phase6.schema import ensure
    ensure(config_path)
    return verify(config_path,home,plan)


def align_rehearsal(config_path, base, *, home=LOCAL):
    """Advance the rehearsal copy only by retained additive history, never delete evidence."""
    config=target(config_path)
    if config['role']!='cade-rehearsal':raise ValueError('Wrong rehearsal role')
    current=accepted_plan(config_path,home)
    if current==base:return verify(config_path,home,base)
    # Only a previously verified accepted lineage may advance this copy.
    old={n['properties']['id']:n for n in current['nodes'] if n['properties']['id']!=MODERN_SCHEMA}
    new={n['properties']['id']:n for n in base['nodes']}
    if any(new.get(k)!=v for k,v in old.items()):raise ValueError('Rehearsal lineage diverged')
    result=transact(config_path,current,base)
    save_plan(home,base)
    return result
