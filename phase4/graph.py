"""Fail-closed atomic additive migration and exact, label-by-label graph verification."""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from neo4j import Query, unit_of_work
from recovery.assets import ROOT, ARTIFACTS, write_json
from recovery.data import load_bundle, TOTALS
from recovery.graph import read_config, connect, verify_identity, expected_records, verify_constraint
from phase4.schema import *
from phase4.plan import build_plan, validate_plan, counts

RUNTIME_FIELDS={'ingestedAt','revisionCreatedAt','publishedAt'}


def legacy_integrity(tx):
    expected=expected_records(load_bundle(ARTIFACTS/'historical-recovery.json'))
    rows=list(tx.run('MATCH (s:State) RETURN labels(s) AS labels, properties(s) AS properties ORDER BY s.name'))
    wanted=sorted(expected,key=lambda r:r['name'])
    if len(rows)!=36 or any(set(r['labels'])!={'State'} for r in rows) or [r['properties'] for r in rows]!=wanted:
        raise ValueError('Legacy State baseline changed')
    for row,old in zip(rows,wanted):
        if any(type(row['properties'][k]) is not type(v) for k,v in old.items() if type(v) in (int,float)):
            raise ValueError('Legacy numeric types changed')
    if tx.run('MATCH (:State)-[r]-() RETURN count(r) AS n').single()['n']:
        raise ValueError('Legacy State relationships changed')
    if tx.run('MATCH (n) WHERE NOT n:State AND NOT n:TemporalEntity RETURN count(n) AS n').single()['n']:
        raise ValueError('Unexpected graph entities; nothing will be replaced')
    return {'states':36,'propertiesUnchanged':True,'totals':{k:sum(r[k] for r in wanted) for k in TOTALS}}


def stored_graph(tx):
    from phase7.schema import OWNER_P7, LABELS_P7
    nodes=[]
    for row in tx.run('MATCH (n) WHERE n:TemporalEntity OR n.owner=$owner RETURN labels(n) AS labels, properties(n) AS properties',owner=OWNER):
        p=dict(row['properties']);labels=set(row['labels']);owner=p.get('owner')
        if owner==OWNER_P7:
            if 'TemporalEntity' not in labels or len(labels)!=2 or len(labels.intersection(LABELS_P7))!=1:
                raise ValueError('Foreign or invalid managed graph entity')
            continue
        if owner!=OWNER or 'TemporalEntity' not in labels or len(labels)!=2 or len(labels.intersection(LABELS))!=1:
            raise ValueError('Foreign or invalid managed graph entity')
        label=next(iter(labels.intersection(LABELS)))
        if 'ingestedAt' not in p or label=='DatasetRevision' and 'revisionCreatedAt' not in p or label=='GraphSchema' and 'publishedAt' not in p:
            raise ValueError('Required actual operation timestamp missing')
        for key in RUNTIME_FIELDS.intersection(p):
            if not isinstance(p[key],str):raise ValueError('Invalid ingestion timestamp type')
            if datetime.fromisoformat(p.pop(key)).tzinfo is None:raise ValueError('Operation timestamps require an explicit timezone')
        nodes.append({'label':label,'properties':p})
    edges=[]
    for row in tx.run('MATCH (a)-[r]->(b) WHERE a:TemporalEntity OR b:TemporalEntity OR r.owner=$owner RETURN a.id AS source, b.id AS target, type(r) AS type, properties(r) AS properties',owner=OWNER):
        props=dict(row['properties'])
        if props.get('owner')==OWNER_P7:
            if set(props)!={'id','owner'}:raise ValueError('Invalid relationship ownership/properties')
            continue
        if set(props)!={'id','owner'} or props['owner']!=OWNER:raise ValueError('Invalid relationship ownership/properties')
        edges.append({'source':row['source'],'target':row['target'],'type':row['type'],**props})
    return nodes,edges


def compare(tx,plan,*,allow_partial=False,allow_publish=False):
    legacy=legacy_integrity(tx)
    nodes,edges=stored_graph(tx)
    expected={n['properties']['id']:n for n in plan['nodes']};actual={n['properties'].get('id'):n for n in nodes}
    expected_edges={e['id']:e for e in plan['relationships']};actual_edges={e['id']:e for e in edges}
    if len(actual)!=len(nodes) or len(actual_edges)!=len(edges):raise ValueError('Duplicate graph entities/relationships')
    publish_from=None
    if allow_publish and SCHEMA_ID in actual and actual[SCHEMA_ID]!=expected[SCHEMA_ID]:
        old,new=actual[SCHEMA_ID]['properties'],expected[SCHEMA_ID]['properties']
        publish_from=old['activeRevisionId']
        if (new['publicationSequence']!=old['publicationSequence']+1
            or {k:v for k,v in old.items() if k not in ('activeRevisionId','publicationSequence')}!={k:v for k,v in new.items() if k not in ('activeRevisionId','publicationSequence')}
            or not any(e['type']=='SUPERSEDES' and e['source']==new['activeRevisionId'] and e['target']==publish_from for e in plan['relationships'])):
            raise ValueError('Invalid explicit revision publication/predecessor')
    for identifier,record in actual.items():
        if identifier==SCHEMA_ID and publish_from:continue
        if identifier not in expected or record!=expected[identifier]:raise ValueError('Conflicting or unexpected temporal entity')
        for k,v in expected[identifier]['properties'].items():
            if type(v) in (int,float) and type(record['properties'][k]) is not type(v):raise ValueError('Temporal numeric type conflict')
    for identifier,record in actual_edges.items():
        if publish_from and record['type']=='HAS_ACCEPTED_REVISION' and record['source']==SCHEMA_ID and record['target']==publish_from:continue
        if record!=expected_edges.get(identifier):raise ValueError('Conflicting or unexpected graph relationship')
    complete=actual==expected and actual_edges==expected_edges
    if not complete and not allow_partial:raise ValueError('Incomplete temporal graph; no reader fallback')
    if not complete and SCHEMA_ID in actual and not publish_from:
        append_candidate = allow_publish and all(
            n['label'] in ('SourceRelease','DatasetRevision','CrimeObservation','PopulationObservation')
            and n['properties'].get('revisionId') != actual[SCHEMA_ID]['properties']['activeRevisionId']
            for identifier,n in expected.items() if identifier not in actual)
        if not append_candidate:raise ValueError('Published snapshot is incomplete; restore or investigate before continuing')
    return {**counts(plan),'legacy':legacy,'complete':complete,'existingManagedNodes':len(nodes),'existingManagedRelationships':len(edges),'publishFrom':publish_from}


def verify_schema(session):
    constraints={r['name']:dict(r) for r in session.run('SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties RETURN name,type,labelsOrTypes,properties')}
    indexes={r['name']:dict(r) for r in session.run('SHOW INDEXES YIELD name,state,labelsOrTypes,properties RETURN name,state,labelsOrTypes,properties')}
    expected_constraints={'ci4_entity_id':('TemporalEntity',['id']),'ci4_jurisdiction_name':('Jurisdiction',['canonicalName'])}
    expected_constraints.update({f'ci4_{label.lower()}_logical_revision':(label,['logicalKey','revisionId']) for label in ('CrimeObservation','PopulationObservation')})
    expected_constraints.update({f'ci4_rel_{name.lower()}':(name,['id']) for name in RELATIONSHIPS})
    for name,(label,properties) in expected_constraints.items():
        row=constraints.get(name,{})
        if row.get('labelsOrTypes')!=[label] or row.get('properties')!=properties or 'UNIQUENESS' not in row.get('type',''):raise ValueError('Required temporal uniqueness constraint missing or incompatible')
    for label in ('CrimeObservation','PopulationObservation'):
        row=indexes.get(f'ci4_{label.lower()}_period',{})
        if row.get('state')!='ONLINE' or row.get('labelsOrTypes')!=[label] or row.get('properties')!=['jurisdictionId','referenceYear','revisionId']:raise ValueError('Temporal period index missing/not online')
    verify_constraint(session)
    return {'uniquenessConstraints':len(expected_constraints),'periodIndexes':2,'requiredSchemaOnline':True}


def checked_plan(config, test_plan=None):
    if test_plan is not None:
        if config['role']!='temporal-test':raise ValueError('Synthetic/additional revision plans are restricted to isolated temporal-test')
        return validate_plan(test_plan)
    return build_plan()


def migrate(config_path=None,*,apply=False,plan_path=None,_test_plan=None,_after_write=None):
    if config_path is None:
        if apply or _test_plan is not None:raise ValueError('Explicit enrolled target required')
        plan=build_plan()
        return {'mode':'dry-run','writes':False,'targetChecked':False,'planSha256':plan['planSha256'],**counts(plan)}
    config=read_config(config_path)
    if config['role'] not in ('primary','staging','temporal-test','phase5-logical'):raise ValueError('Migration role rejected')
    if _after_write is not None and config['role']!='temporal-test':raise ValueError('Failure injection requires isolated test role')
    plan=checked_plan(config,_test_plan)
    if plan_path is not None:
        supplied=json.loads(Path(plan_path).read_text(encoding='utf-8'))
        if _test_plan is not None or supplied!=plan:raise ValueError('Supplied plan differs from fresh protected-source reconstruction')
        plan=supplied
    from recovery.local_neo4j import config_for_role
    _,enrolled,_=config_for_role(config['role'])
    if enrolled!=config:raise ValueError('Migration requires the exact dedicated role enrollment')
    if apply and config['role']=='primary':
        from recovery.backup import verify_archive
        gate=json.loads((ROOT/'phase4/evidence/rehearsal.json').read_text())
        backup=json.loads((ROOT/'phase4/evidence/pre-migration-backup.json').read_text())
        if gate.get('status')!='passed' or gate.get('planSha256')!=plan['planSha256'] or not gate.get('allRequiredChecksPassed'):
            raise ValueError('Primary migration requires passing isolated rehearsal evidence')
        verify_archive(ROOT/backup['archive'],ROOT/backup['manifest'])
        verify(ROOT/'.recovery-local/staging.local.json')
    with connect(config) as driver,driver.session(database=config['database']) as session:
        verify_identity(session,config)
        before=session.execute_read(lambda tx:compare(tx,plan,allow_partial=True,allow_publish=_test_plan is not None))
        summary={'mode':'apply' if apply else 'dry-run','writes':False,'targetChecked':True,'role':config['role'],'planSha256':plan['planSha256'],'before':before}
        if not apply:return summary
        for ddl in DDL:session.run(Query(ddl,timeout=30)).consume()
        session.run('CALL db.awaitIndexes(30)').consume()
        summary['schema']=verify_schema(session)
        if before['complete']:
            summary['after']=before;summary['idempotent']=True;return summary
        @unit_of_work(timeout=60)
        def atomic(tx):
            current=compare(tx,plan,allow_partial=True,allow_publish=_test_plan is not None)
            stamp=datetime.now(timezone.utc).isoformat()
            for label in LABELS:
                rows=[n['properties'] for n in plan['nodes'] if n['label']==label]
                tx.run(f'UNWIND $rows AS row MERGE (n:TemporalEntity:{label} {{id:row.id}}) ON CREATE SET n += row, n.ingestedAt=$stamp',rows=rows,stamp=stamp).consume()
            if current['publishFrom']:
                tx.run('MATCH (s:GraphSchema {id:$id,owner:$owner})-[r:HAS_ACCEPTED_REVISION]->(old:DatasetRevision {id:$old}) DELETE r',id=SCHEMA_ID,owner=OWNER,old=current['publishFrom']).consume()
                tx.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) SET s.activeRevisionId=$revision,s.publicationSequence=$sequence,s.publishedAt=$stamp',id=SCHEMA_ID,owner=OWNER,revision=plan['activeRevisionId'],sequence=next(n['properties']['publicationSequence'] for n in plan['nodes'] if n['label']=='GraphSchema'),stamp=stamp).consume()
            tx.run('MATCH (r:DatasetRevision {owner:$owner}) WHERE r.revisionCreatedAt IS NULL SET r.revisionCreatedAt=$stamp',owner=OWNER,stamp=stamp).consume()
            tx.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) WHERE s.publishedAt IS NULL SET s.publishedAt=$stamp',id=SCHEMA_ID,owner=OWNER,stamp=stamp).consume()
            for kind in RELATIONSHIPS:
                rows=[r for r in plan['relationships'] if r['type']==kind]
                tx.run(f'UNWIND $rows AS row MATCH (a:TemporalEntity {{id:row.source}}), (b:TemporalEntity {{id:row.target}}) MERGE (a)-[r:{kind} {{id:row.id}}]->(b) ON CREATE SET r.owner=$owner',rows=rows,owner=OWNER).consume()
            if _after_write is not None:_after_write(tx)
            return compare(tx,plan)
        summary['after']=session.execute_write(atomic);summary['writes']=True;summary['idempotent']=False
        return summary


def verify(config_path,*,_test_plan=None):
    config=read_config(config_path);plan=checked_plan(config,_test_plan)
    with connect(config) as driver,driver.session(database=config['database']) as session:
        verify_identity(session,config)
        result=session.execute_read(lambda tx:compare(tx,plan))
        result.update(schema=verify_schema(session),role=config['role'],activeRevisionId=plan['activeRevisionId'],planSha256=plan['planSha256'])
        return result


def verify_compatible(config_path,*,require_temporal=False,reader_mode=None):
    config=read_config(config_path)
    with connect(config) as driver,driver.session(database=config['database']) as session:
        verify_identity(session,config)
        legacy=session.execute_read(legacy_integrity)
        if reader_mode=='legacy':
            verify_constraint(session)
            return {'readerAvailable':'legacy','legacy':legacy,'temporalValidation':'not-used-by-explicit-legacy-reader','notice':'Only the preserved State baseline is selected; no temporal fallback is implied.'}
        marker=session.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) RETURN s.id AS id',id=SCHEMA_ID,owner=OWNER).single()
        if not marker:
            if require_temporal or reader_mode=='temporal' or session.run('MATCH (n) RETURN count(n) AS n').single()['n']!=36 or session.run('MATCH ()-[r]->() RETURN count(r) AS n').single()['n']:
                raise ValueError('Temporal graph not published or unexpected partial state')
            verify_constraint(session)
            return {'readerAvailable':'legacy','legacy':legacy}
    # Phase 5 keeps the Phase 4 marker/revision intact and adds a separate,
    # explicitly published official snapshot. Exact expanded integrity is required.
    with connect(config) as driver, driver.session(database=config['database']) as session:
        modern = session.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) RETURN s.id AS id', id='ci:official-data-schema', owner=OWNER).single()
        demographic = session.run('MATCH (s:GraphSchema {id:$id,owner:$owner}) RETURN s.id AS id', id='ci:demographic-schema', owner='crime-intel-phase7-v1').single()
    result = None
    if modern:
        with connect(config) as driver, driver.session(database=config['database']) as session:
            cade = session.run('MATCH (s:GraphSchema {id:$id,owner:$owner,migrationVersion:"cade-v1"}) RETURN s.id AS id',id='ci:official-data-schema',owner=OWNER).single()
        if cade:
            from phase6.graph import verify as verify_cade
            result = {'readerAvailable':'temporal','temporal':verify_cade(config_path)}
        else:
            from phase5.graph import verify as verify_official
            result = {'readerAvailable':'temporal','temporal':verify_official(config_path)}
    else:
        result = {'readerAvailable':'temporal','temporal':verify(config_path)}
    if demographic:
        from phase7.graph import verify as verify_demographic
        result['demographic'] = verify_demographic(config_path)
    return result
