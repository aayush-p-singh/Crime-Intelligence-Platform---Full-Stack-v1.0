"""Deterministic evidence-only migration plan; immutable retained inputs are never edited."""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from recovery.assets import ROOT, ARTIFACTS, content_hash, verify_originals, write_json
from recovery.data import build_bundle, EXPECTED_NAMES
from phase4.schema import *


def identity(kind, *parts):
    return f"ci:{kind}:" + hashlib.sha256(json.dumps(parts,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()[:32]


def node(label, identifier, **properties):
    props={"id":identifier,"owner":OWNER,"schemaVersion":SCHEMA_VERSION,**properties}
    return {"label":label,"properties":props}


def edge(kind, source, target):
    return {"type":kind,"source":source,"target":target,"id":identity('edge',kind,source,target),"owner":OWNER}


def registry():
    rows=json.loads((ROOT/'phase4/jurisdictions.json').read_text(encoding='utf-8'))
    if len(rows)!=36 or {r['canonicalName'] for r in rows}!=set(EXPECTED_NAMES) or len({r['id'] for r in rows})!=36:
        raise ValueError('Invalid stable jurisdiction registry')
    return rows


def build_plan():
    bundle,quality,corrections,lineage=build_bundle()
    hashes=verify_originals()
    locations={r['name']:r for r in lineage}
    records={r['name']:r for r in bundle['records']}
    nodes,edges=[],[]
    revision=identity('revision',bundle['content_sha256'],MIGRATION_VERSION)
    sources={name:identity('source',name,checksum) for name,checksum in hashes.items() if name.startswith('data/')}
    for name,identifier in sources.items():
        nodes.append(node('SourceRelease',identifier,artifact=name,contentSha256=hashes[name],sourceAuthority='retained-derived-source',provenanceStatus='repository-reconciled-not-independently-source-certified',publicationDateStatus='unknown',retrievalDateStatus='unknown',title=Path(name).name))
        edges.append(edge('BELONGS_TO_RELEASE',revision,identifier))
    nodes.append(node('DatasetRevision',revision,datasetSha256=content_hash(bundle['records']),sourceContentSha256=bundle['content_sha256'],transformationVersion=MIGRATION_VERSION,revisionStatus='reconciled',correctionDescription='Phase 2 validated extraction; restores 178 A&N and 126 merged-UT women-crime counts; missing Census populations and boundary limitations retained'))
    nodes.append(node('GraphSchema',SCHEMA_ID,activeRevisionId=revision,migrationVersion=MIGRATION_VERSION,status='complete',publicationSequence=1))
    edges.append(edge('HAS_ACCEPTED_REVISION',SCHEMA_ID,revision))
    categories={
        'ci:category:ipc-sll-total': {'canonicalName':'Aggregate IPC and SLL registered crimes','definition':'Retained aggregate registered cases; constituent categories unavailable','classificationSystem':'retained-IPC-plus-SLL-aggregate','classificationVersion':'repository-2020-2022-definition-unverified','aggregationPolicy':'Mutually exclusive jurisdictions may be summed within the same metric and year; never sum this aggregate with overlapping women-crime counts'},
        'ci:category:women-crime': {'canonicalName':'Crimes against women','definition':'Retained aggregate reported cases against women; not a count of victims','classificationSystem':'retained-women-crime-aggregate','classificationVersion':'repository-2022-definition-unverified','aggregationPolicy':'Overlaps IPC/SLL total; cannot be added to total registered crimes'},
    }
    for identifier,props in categories.items():nodes.append(node('CrimeCategory',identifier,**props))
    for jurisdiction in registry():
        jid=jurisdiction['id']; name=jurisdiction['canonicalName']; record=records[name];loc=locations[name]
        nodes.append(node('Jurisdiction',jid,**{k:v for k,v in jurisdiction.items() if k!='id'},qualityFlags=record['dataQuality']))
        report_boundary=identity('boundary',jid,'retained-reporting-2020-2022')
        nodes.append(node('BoundaryVersion',report_boundary,jurisdictionId=jid,boundaryContext='retained-reporting-2020-2022',verificationStatus='unresolved-exact-validity-dates',description='Jurisdiction geography used by retained 2020-2022 tables; no independently verified effective dates or official equivalence mapping',sourceArtifact='data/ipc_sll_statewise.csv'))
        edges.append(edge('HAS_BOUNDARY_VERSION',jid,report_boundary))
        census_boundary=None
        if 'population2011' in record:
            census_boundary=identity('boundary',jid,'retained-census-2011')
            incompatible='CENSUS_2011_BOUNDARY_INCOMPATIBLE_WITH_2022' in record['dataQuality']
            nodes.append(node('BoundaryVersion',census_boundary,jurisdictionId=jid,boundaryContext='retained-census-2011',verificationStatus='incompatible-with-2022' if incompatible else 'retained-join-equivalence-not-independently-certified',description='Retained 2011 Census geography; no invented effective dates; comparison to reporting geography requires an explicit compatibility decision',sourceArtifact='data/population_census_2011.xlsx'))
            edges.append(edge('HAS_BOUNDARY_VERSION',jid,census_boundary))
        def observation(label,year,metric,category,value,method,artifacts,locator,transformation,boundary,original=None,original_unit=None):
            logical=identity('metric',jid,year,metric,category or 'population')
            identifier=identity('observation',logical,revision)
            props=dict(logicalKey=logical,jurisdictionId=jid,referenceYear=year,metricType=metric,unit=METRIC_UNITS[metric],availability='available' if value is not None else 'unavailable',observationMethod=method,sourceAuthority='retained-derived-source',validationStatus='reconciled',revisionId=revision,sourceArtifacts=artifacts,sourceLocator=json.dumps(locator,sort_keys=True),transformation=transformation,qualityFlags=record['dataQuality'])
            if value is not None:props['value']=value
            else:props['unavailableReason']='No compatible retained 2011 population for this jurisdiction; never imputed as zero'
            if category:props['categoryId']=category
            if boundary:props['boundaryId']=boundary
            if original is not None:props.update(originalValue=original,originalUnit=original_unit)
            nodes.append(node(label,identifier,**props))
            edges.append(edge('HAS_CRIME_OBSERVATION' if label=='CrimeObservation' else 'HAS_POPULATION_OBSERVATION',jid,identifier))
            edges.append(edge('DERIVED_FROM',identifier,revision))
            if category:edges.append(edge('CLASSIFIED_AS',identifier,category))
            if boundary:edges.append(edge('APPLIES_TO_BOUNDARY',identifier,boundary))
        ipc='data/ipc_sll_statewise.csv';women='data/women_crime_statewise.csv';processed='data/processed/final_project_dataset.csv';census='data/population_census_2011.xlsx'
        for year in (2020,2021,2022):
            observation('CrimeObservation',year,'registered_cases','ci:category:ipc-sll-total',record[f'crime{year}'],'reported',[ipc,processed],{'csvLines':loc['ipc_lines'],'processedLine':loc['processed_line'],'field':f'Crime_{year}'},'Validated raw IPC/SLL extraction reconciled against retained processed count',report_boundary)
        for field,metric in [('crimeRate','published_crime_rate'),('chargesheetRate','chargesheet_rate')]:
            observation('CrimeObservation',2022,metric,'ci:category:ipc-sll-total',record[field],'reported',[ipc],{'csvLines':loc['ipc_lines'],'field':field},'Preserve published retained metric; denominator definition not independently source-certified',report_boundary)
        observation('CrimeObservation',2022,'registered_cases','ci:category:women-crime',record['womenCrime'],'reported',[women],{'csvLines':loc['women_lines'],'field':'2022 reported cases'},'Validated raw women-crime count; split merged-UT row assembled where applicable',report_boundary)
        observation('CrimeObservation',2022,'share_registered_cases','ci:category:women-crime',record['womenCrimePercent'],'derived',[women,ipc],{'womenLines':loc['women_lines'],'ipcLines':loc['ipc_lines']},'womenCrime / crime2022 * 100; overlapping share, not a population-normalized women-crime rate',report_boundary)
        observation('PopulationObservation',2022,'population',None,record['population2022Persons'],'projected',[ipc],{'csvLines':loc['ipc_lines'],'field':'projected population 2022'},'original lakh * 100000 -> persons; projection methodology not independently verified',report_boundary,record['population2022'],'lakh')
        observation('PopulationObservation',2011,'population',None,record.get('population2011'),'reported-census',[processed,census],{'processedLine':loc['processed_line'],'sheet':loc['census_sheet'],'cells':loc['census_total_population_cells']},'Validated retained Census join; preserve missingness and historical geographic qualification',census_boundary,record.get('population2011'),'persons')
    logical_keys=sorted(n['properties']['logicalKey'] for n in nodes if n['label'].endswith('Observation'))
    next(n['properties'] for n in nodes if n['label']=='DatasetRevision')['logicalKeys']=logical_keys
    next(n['properties'] for n in nodes if n['label']=='GraphSchema')['compatibilityLogicalKeys']=logical_keys
    plan={'schemaVersion':SCHEMA_VERSION,'migrationVersion':MIGRATION_VERSION,'owner':OWNER,'sourceHashes':hashes,'activeRevisionId':revision,'nodes':sorted(nodes,key=lambda n:n['properties']['id']),'relationships':sorted(edges,key=lambda r:r['id'])}
    plan['planSha256']=content_hash(plan)
    validate_plan(plan)
    return plan


def validate_plan(plan):
    if plan.get('schemaVersion')!=SCHEMA_VERSION or plan.get('owner')!=OWNER or plan.get('sourceHashes')!=verify_originals():raise ValueError('Unexpected schema/ownership/source checksums')
    body={k:v for k,v in plan.items() if k!='planSha256'}
    if plan.get('planSha256')!=content_hash(body):raise ValueError('Plan checksum mismatch')
    by_id={n['properties'].get('id'):n for n in plan['nodes']}
    if len(by_id)!=len(plan['nodes']) or len({r['id'] for r in plan['relationships']})!=len(plan['relationships']):raise ValueError('Duplicate node or relationship identity')
    logical=set()
    for n in plan['nodes']:
        label,p=n['label'],n['properties']
        if label not in LABELS or not p.get('id') or p.get('owner')!=OWNER or p.get('schemaVersion')!=SCHEMA_VERSION:raise ValueError('Invalid node identity')
        required=OBSERVATION_REQUIRED if label in ('CrimeObservation','PopulationObservation') else REQUIRED[label]
        if any(k not in p for k in required):raise ValueError('Required field missing')
        if any(v is None or isinstance(v,dict) or isinstance(v,float) and not math.isfinite(v) for v in p.values()):raise ValueError('Unsupported/nonfinite stored property')
        if label.endswith('Observation'):
            key=(label,p['logicalKey'],p['revisionId'])
            if key in logical:raise ValueError('Duplicate logical metric within revision')
            logical.add(key)
            expected_key=identity('metric',p['jurisdictionId'],p['referenceYear'],p['metricType'],p.get('categoryId','population'))
            if p['logicalKey']!=expected_key or p['id']!=identity('observation',expected_key,p['revisionId']):raise ValueError('Observation identity mismatch')
            if type(p['referenceYear']) is not int or not 1900<=p['referenceYear']<=2200 or p['metricType'] not in METRIC_UNITS or p['unit']!=METRIC_UNITS[p['metricType']]:raise ValueError('Invalid period/metric/unit')
            if p['availability']=='available':
                value=p.get('value')
                if type(value) not in (int,float) or not math.isfinite(value) or value<0:raise ValueError('Invalid observation number')
                if p['metricType'] in ('registered_cases','population') and type(value) is not int:raise ValueError('Count/persons must be integer')
                if p['unit']=='percent' and value>100:raise ValueError('Invalid percentage')
            elif p['availability']!='unavailable' or 'value' in p or not p.get('unavailableReason'):raise ValueError('Invalid missing-value semantics')
    outgoing={identifier:[] for identifier in by_id};incoming={identifier:[] for identifier in by_id}
    for r in plan['relationships']:
        if r['type'] not in RELATIONSHIPS or r['owner']!=OWNER or r['id']!=identity('edge',r['type'],r['source'],r['target']):raise ValueError('Invalid relationship identity/type')
        if r['source'] not in by_id or r['target'] not in by_id:raise ValueError('Orphan relationship')
        a,b=RELATIONSHIPS[r['type']];a=(a,) if isinstance(a,str) else a
        if by_id[r['source']]['label'] not in a or by_id[r['target']]['label']!=b:raise ValueError('Relationship direction/type mismatch')
        outgoing[r['source']].append(r);incoming[r['target']].append(r)
    for identifier,n in by_id.items():
        p,label=n['properties'],n['label'];out=outgoing[identifier]
        count=lambda t:sum(r['type']==t for r in out)
        if label.endswith('Observation'):
            if count('DERIVED_FROM')!=1 or count('CLASSIFIED_AS')!=(1 if label=='CrimeObservation' else 0) or count('APPLIES_TO_BOUNDARY')!=(1 if p.get('boundaryId') else 0):raise ValueError('Observation cardinality invalid')
            parent='HAS_CRIME_OBSERVATION' if label=='CrimeObservation' else 'HAS_POPULATION_OBSERVATION'
            parents=[r for r in incoming[identifier] if r['type']==parent]
            if len(parents)!=1 or parents[0]['source']!=p['jurisdictionId']:raise ValueError('Orphan/multiple jurisdiction observation')
            targets={r['type']:r['target'] for r in out}
            for field,kind in [('revisionId','DERIVED_FROM'),('categoryId','CLASSIFIED_AS'),('boundaryId','APPLIES_TO_BOUNDARY')]:
                if p.get(field)!=targets.get(kind):raise ValueError('Observation property/edge mismatch')
            if p.get('boundaryId') and by_id[p['boundaryId']]['properties']['jurisdictionId']!=p['jurisdictionId']:raise ValueError('Cross-jurisdiction boundary')
        if label=='DatasetRevision' and count('BELONGS_TO_RELEASE')<1:raise ValueError('Revision has no source lineage')
        if label=='BoundaryVersion':
            parents=[r for r in incoming[identifier] if r['type']=='HAS_BOUNDARY_VERSION']
            if len(parents)!=1 or parents[0]['source']!=p['jurisdictionId']:raise ValueError('Orphan/multiple-parent boundary')
    schema=by_id.get(SCHEMA_ID,{}).get('properties',{})
    if schema.get('status')!='complete' or schema.get('activeRevisionId')!=plan['activeRevisionId'] or [r['target'] for r in outgoing.get(SCHEMA_ID,[]) if r['type']=='HAS_ACCEPTED_REVISION']!=[plan['activeRevisionId']]:raise ValueError('Invalid accepted snapshot')
    for n in plan['nodes']:
        p,label=n['properties'],n['label']
        if not all(isinstance(p.get(k),str) and p[k] for k in ('id','owner')):raise ValueError('Invalid required string field')
        if type(p.get('schemaVersion')) is not int:raise ValueError('Invalid schema version type')
        for key in ('aliases','qualityFlags','sourceArtifacts','logicalKeys','compatibilityLogicalKeys'):
            if key in p and (not isinstance(p[key],list) or any(not isinstance(v,str) for v in p[key]) or len(p[key])!=len(set(p[key]))):raise ValueError('Invalid list property')
        if label=='DatasetRevision':
            actual_keys=sorted(o['properties']['logicalKey'] for o in plan['nodes'] if o['label'].endswith('Observation') and o['properties']['revisionId']==p['id'])
            if p.get('logicalKeys')!=actual_keys:raise ValueError('Revision coverage manifest differs from observations')
        if label.endswith('Observation'):
            if p['validationStatus'] not in ('reconciled','provisional','source-verified','unverified','rejected') or p['sourceAuthority'] not in ('retained-derived-source','government-source','synthetic-test-only','unverified-external-source') or p['observationMethod'] not in ('reported','reported-census','derived','estimated','projected','predicted','synthetic-test-only'):raise ValueError('Invalid independent evidence classifications')
            artifacts={by_id[r['target']]['properties']['artifact'] for r in outgoing[p['revisionId']] if r['type']=='BELONGS_TO_RELEASE'}
            if not p['sourceArtifacts'] or not set(p['sourceArtifacts']).issubset(artifacts):raise ValueError('Observation source lineage is incomplete')
        required=OBSERVATION_REQUIRED if label.endswith('Observation') else REQUIRED[label]
        for key in required:
            if key in ('referenceYear','publicationSequence'):
                if type(p[key]) is not int:raise ValueError('Required integral property type invalid')
            elif key not in ('aliases','qualityFlags','sourceArtifacts','logicalKeys','compatibilityLogicalKeys') and not isinstance(p[key],str):raise ValueError('Required string property type invalid')
    accepted=by_id[plan['activeRevisionId']]['properties']
    if accepted.get('revisionStatus')!='reconciled' or not schema.get('compatibilityLogicalKeys') or not set(schema['compatibilityLogicalKeys']).issubset(accepted['logicalKeys']):raise ValueError('Accepted revision cannot publish an incomplete compatibility snapshot')
    observations={(p['revisionId'],p['jurisdictionId'],p['referenceYear'],p['metricType'],p.get('categoryId','population')):p for n in plan['nodes'] if n['label'].endswith('Observation') for p in [n['properties']]}
    from recovery.data import lakh_to_persons
    for p in observations.values():
        if p['metricType']=='population' and p['availability']=='available':
            original=p.get('originalValue');unit=p.get('originalUnit')
            if type(original) not in (int,float) or unit not in ('lakh','persons') or p['value']!=(lakh_to_persons(original) if unit=='lakh' else original):raise ValueError('Population original unit/value conversion mismatch')
        if p['metricType']=='share_registered_cases':
            prefix=(p['revisionId'],p['jurisdictionId'],p['referenceYear'],'registered_cases')
            numerator=observations.get((*prefix,'ci:category:women-crime'),{}).get('value')
            denominator=observations.get((*prefix,'ci:category:ipc-sll-total'),{}).get('value')
            if numerator is None or not denominator or not math.isclose(p.get('value',float('nan')),numerator/denominator*100,rel_tol=1e-12):raise ValueError('Derived share differs from evidenced numerator/denominator')
    return plan


def counts(plan):
    return {'labels':dict(sorted(Counter(n['label'] for n in plan['nodes']).items())),'relationships':dict(sorted(Counter(r['type'] for r in plan['relationships']).items())),'managedNodes':len(plan['nodes']),'managedRelationships':len(plan['relationships'])}


def export_plan():
    plan=build_plan()
    write_json(ROOT/'phase4/artifacts/temporal-plan.json',plan)
    write_json(ROOT/'phase4/artifacts/expected-counts.json',counts(plan))
    return counts(plan)
