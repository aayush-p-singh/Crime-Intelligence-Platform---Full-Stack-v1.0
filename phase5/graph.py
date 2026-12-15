"""Verified additive ingestion and separate atomic publication; no global deletion."""
import copy
import json
import time
from datetime import datetime, timezone

from neo4j import unit_of_work
from recovery.assets import ROOT, write_json
from recovery.graph import read_config, connect, verify_identity
from recovery.local_neo4j import config_for_role
from recovery.backup import verify_archive
from phase4.graph import compare, verify_schema
from phase4.plan import build_plan as baseline_plan, counts
from phase4.schema import LABELS, RELATIONSHIPS, OWNER
from phase5.plan import build_plan, MODERN_SCHEMA


def selected(plan, publish):
    plan = copy.deepcopy(plan)
    if not publish:
        plan['nodes'] = [n for n in plan['nodes'] if n['properties']['id'] != MODERN_SCHEMA]
        plan['relationships'] = [e for e in plan['relationships'] if e['source'] != MODERN_SCHEMA]
    return plan


def inspect(tx, plan):
    """Accept only the exact baseline, exact staged candidate or exact published plan."""
    try:
        result = compare(tx, plan)
        return 'published', result
    except ValueError:
        try:
            return 'candidate', compare(tx, selected(plan, False))
        except ValueError:
            return 'baseline', compare(tx, baseline_plan())


def verify(config_path, *, require_published=True):
    config = read_config(config_path)
    plan = build_plan()
    with connect(config) as driver, driver.session(database='neo4j') as session:
        verify_identity(session, config)
        stage, result = session.execute_read(lambda tx: inspect(tx, plan))
        if require_published and stage != 'published':
            raise ValueError('Official dataset is not published')
        result.update(stage=stage, schema=verify_schema(session), planSha256=plan['planSha256'],
                      acceptedRevisionId=plan['modernRevisionId'] if stage == 'published' else plan['activeRevisionId'],
                      totalNodes=result['managedNodes'] + 36, role=config['role'])
        return result


def ingest(config_path, *, apply=False, publish=False, _failure=None):
    config = read_config(config_path)
    if config['role'] not in ('primary', 'staging', 'temporal-test', 'phase5-logical') or config_for_role(config['role'])[1] != config:
        raise ValueError('Wrong ingestion target enrollment')
    if _failure and config['role'] != 'temporal-test':
        raise ValueError('Failure injection only on isolated temporal-test')
    plan = build_plan()
    if publish and not apply:
        raise ValueError('Publication requires explicit apply')
    if apply and config['role'] == 'primary':
        gate = json.loads((ROOT / 'phase5/evidence/rehearsal.json').read_text())
        backup = json.loads((ROOT / 'phase5/evidence/pre-backup.json').read_text())
        if gate.get('status') != 'passed' or gate.get('planSha256') != plan['planSha256'] or not gate.get('failureIsolationVerified'):
            raise ValueError('Primary publication gate not satisfied')
        verify_archive(ROOT / backup['archive'], ROOT / backup['manifest'])
        verify(ROOT / '.recovery-local/staging.local.json')
    start = time.perf_counter()
    with connect(config) as driver, driver.session(database='neo4j') as session:
        verify_identity(session, config)
        stage, before = session.execute_read(lambda tx: inspect(tx, plan))
        report = {'mode': 'apply' if apply else 'dry-run', 'writes': False, 'publicationRequested': publish,
                  'role': config['role'], 'beforeStage': stage, 'planSha256': plan['planSha256'],
                  'before': before, 'proposed': counts(selected(plan, publish))}
        if not apply or stage == 'published' or stage == 'candidate' and not publish:
            report.update(idempotent=stage != 'baseline', durationSeconds=time.perf_counter() - start)
            return report
        target = selected(plan, publish)
        @unit_of_work(timeout=120)
        def atomic(tx):
            inspect(tx, plan)
            stamp = datetime.now(timezone.utc).isoformat()
            for label in LABELS:
                rows = [n['properties'] for n in target['nodes'] if n['label'] == label]
                tx.run(f'UNWIND $rows AS row MERGE (n:TemporalEntity:{label} {{id:row.id}}) ON CREATE SET n += row, n.ingestedAt=$stamp', rows=rows, stamp=stamp).consume()
            tx.run('MATCH (r:DatasetRevision {id:$id,owner:$owner}) WHERE r.revisionCreatedAt IS NULL SET r.revisionCreatedAt=$stamp', id=plan['modernRevisionId'], owner=OWNER, stamp=stamp).consume()
            if publish:
                tx.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) WHERE s.publishedAt IS NULL SET s.publishedAt=$stamp', id=MODERN_SCHEMA, owner=OWNER, stamp=stamp).consume()
            for kind in RELATIONSHIPS:
                rows = [e for e in target['relationships'] if e['type'] == kind]
                tx.run(f'UNWIND $rows AS row MATCH (a:TemporalEntity {{id:row.source}}),(b:TemporalEntity {{id:row.target}}) MERGE (a)-[r:{kind} {{id:row.id}}]->(b) ON CREATE SET r.owner=$owner', rows=rows, owner=OWNER).consume()
            if _failure:
                _failure(tx)
            return compare(tx, target)
        report.update(after=session.execute_write(atomic), writes=True, idempotent=False,
                      durationSeconds=time.perf_counter() - start)
        return report


def unpublish_test(config_path):
    """Test-only selection rollback; observations and previous snapshots survive."""
    config = read_config(config_path)
    if config['role'] != 'temporal-test':
        raise ValueError('Publication rollback test must be isolated')
    verify(config_path)
    with connect(config) as driver, driver.session(database='neo4j') as session:
        verify_identity(session, config)
        session.execute_write(lambda tx: tx.run('MATCH (s:GraphSchema {id:$id,owner:$owner})-[r:HAS_ACCEPTED_REVISION]->() DELETE r,s', id=MODERN_SCHEMA, owner=OWNER).consume())
    return verify(config_path, require_published=False)


def cleanup_test(config_path):
    """Remove only a verified expansion delta, exclusively on temporal-test."""
    config = read_config(config_path)
    if config['role'] != 'temporal-test':
        raise ValueError('Cleanup is prohibited outside isolated temporal-test')
    plan = build_plan()
    baseline = baseline_plan()
    old_nodes = {n['properties']['id'] for n in baseline['nodes']}
    old_edges = {e['id'] for e in baseline['relationships']}
    with connect(config) as driver, driver.session(database='neo4j') as session:
        verify_identity(session, config)
        def atomic(tx):
            inspect(tx, plan)
            tx.run('MATCH ()-[r]->() WHERE r.owner=$owner AND r.id IN $ids DELETE r', owner=OWNER, ids=[e['id'] for e in plan['relationships'] if e['id'] not in old_edges]).consume()
            tx.run('MATCH (n:TemporalEntity) WHERE n.owner=$owner AND n.id IN $ids DELETE n', owner=OWNER, ids=[n['properties']['id'] for n in plan['nodes'] if n['properties']['id'] not in old_nodes]).consume()
            return compare(tx, baseline)
        return session.execute_write(atomic)
