"""Immutable successor snapshots reuse the Phase 4 schema and Phase 5 statistics."""
import copy
import json
from pathlib import Path

from recovery.assets import content_hash, sha256
from phase4.plan import node, edge, identity, validate_plan
from phase5.plan import MODERN_SCHEMA


def seal(plan):
    plan['nodes'].sort(key=lambda n:n['properties']['id'])
    plan['relationships'].sort(key=lambda e:e['id'])
    plan['planSha256'] = content_hash({k:v for k,v in plan.items() if k != 'planSha256'})
    return validate_plan(plan)


def validate_snapshot(plan):
    """Every represented State metric has complete coverage; missing values stay explicit."""
    current=plan['modernRevisionId']
    jurisdictions={n['properties']['id'] for n in plan['nodes'] if n['label']=='Jurisdiction'}
    categories={n['properties']['id']:n['properties'] for n in plan['nodes'] if n['label']=='CrimeCategory'}
    groups={}
    for n in plan['nodes']:
        p=n['properties']
        if n['label'].endswith('Observation') and p['revisionId']==current:
            key=(n['label'],p['referenceYear'],p['metricType'],p.get('categoryId'))
            groups.setdefault(key,set()).add(p['jurisdictionId'])
    if len(jurisdictions)!=36 or any(rows!=jurisdictions for rows in groups.values()):
        raise ValueError('Incomplete candidate State/UT metric coverage')
    years={key[1] for key in groups if key[0]=='CrimeObservation' and key[2]=='registered_cases'}
    for year in years:
        if year<=2022:continue
        families={categories[key[3]].get('family') for key in groups if key[0]=='CrimeObservation' and key[1]==year and key[2]=='registered_cases'}
        if not {'total','women','cyber'}.issubset(families):raise ValueError('Incomplete core annual collection')
    return plan


def successor(base, updates, sources, *, registry_hash, synthetic=False):
    """Updates are verified observation properties; complete prior coverage is copied."""
    old = base['modernRevisionId']
    by_id = {n['properties']['id']:n for n in base['nodes']}
    prior = {n['properties']['logicalKey']:n for n in base['nodes']
             if n['label'].endswith('Observation') and n['properties']['revisionId'] == old}
    updates = copy.deepcopy(updates)
    if len({n['properties']['logicalKey'] for n in updates}) != len(updates):
        raise ValueError('Duplicate candidate observations')
    changed = []
    added = []
    for n in updates:
        p=n['properties']; previous=prior.get(p['logicalKey'])
        if synthetic != (p['sourceAuthority'] == 'synthetic-test-only'):
            raise ValueError('Candidate authority does not match execution policy')
        if previous:
            fields=('value','availability','unit','boundaryId','denominatorDefinition','denominatorOriginalValue','denominatorReferenceYear','originalValue','originalUnit','projectionMethod','observationMethod')
            if any(previous['properties'].get(k) != p.get(k) for k in fields):
                changed.append(p['logicalKey'])
        else:
            added.append(p['logicalKey'])
    digest=content_hash({'base':base['planSha256'],'updates':updates,'sources':sources,'registry':registry_hash})
    revision=identity('revision',old,digest,'cade-v1')
    plan=copy.deepcopy(base)
    source_nodes={n['properties']['id']:n for n in sources}
    if any(n['label'] not in ('SourceRelease','CrimeCategory','BoundaryVersion') for n in sources):
        raise ValueError('Unsupported candidate definition node')
    for key,n in source_nodes.items():
        if key in by_id and n != by_id[key]:
            raise ValueError('Accepted source/definition cannot be overwritten')
        if key not in by_id:plan['nodes'].append(n)
    selected=copy.deepcopy(prior)
    selected.update({n['properties']['logicalKey']:n for n in updates})
    release_ids={e['target'] for e in base['relationships'] if e['type']=='BELONGS_TO_RELEASE' and e['source']==old}
    release_ids.update(n['properties']['id'] for n in sources if n['label']=='SourceRelease')
    for n in selected.values():
        p=n['properties'].copy()
        p['revisionId']=revision;p['id']=identity('observation',p['logicalKey'],revision)
        plan['nodes'].append({'label':n['label'],'properties':p})
        plan['relationships'].append(edge('DERIVED_FROM',p['id'],revision))
        plan['relationships'].append(edge('HAS_CRIME_OBSERVATION' if n['label']=='CrimeObservation' else 'HAS_POPULATION_OBSERVATION',p['jurisdictionId'],p['id']))
        for field,kind in [('categoryId','CLASSIFIED_AS'),('boundaryId','APPLIES_TO_BOUNDARY')]:
            if p.get(field):plan['relationships'].append(edge(kind,p['id'],p[field]))
    # Approved boundary additions still need their exact parent relationship.
    existing_edges={e['id'] for e in plan['relationships']}
    for n in sources:
        if n['label']=='BoundaryVersion':
            e=edge('HAS_BOUNDARY_VERSION',n['properties']['jurisdictionId'],n['properties']['id'])
            if e['id'] not in existing_edges:plan['relationships'].append(e)
    plan['nodes'].append(node('DatasetRevision',revision,datasetSha256=digest,sourceContentSha256=digest,
        transformationVersion='cade-v1',revisionStatus='reconciled',correctionDescription='Explicit immutable successor; original observations remain retained',
        logicalKeys=sorted(selected)))
    plan['relationships'].extend(edge('BELONGS_TO_RELEASE',revision,s) for s in sorted(release_ids))
    plan['relationships'].append(edge('SUPERSEDES',revision,old))
    marker=next(n['properties'] for n in plan['nodes'] if n['properties']['id']==MODERN_SCHEMA)
    marker.update(activeRevisionId=revision,migrationVersion='cade-v1',publicationSequence=marker['publicationSequence']+1)
    plan['relationships']=[e for e in plan['relationships'] if not(e['source']==MODERN_SCHEMA and e['type']=='HAS_ACCEPTED_REVISION')]
    plan['relationships'].append(edge('HAS_ACCEPTED_REVISION',MODERN_SCHEMA,revision))
    plan['modernRevisionId']=revision
    seal(plan)
    validate_snapshot(plan)
    reasons=[]
    if changed:reasons.append('correction-to-accepted-values')
    if any(n['label'] in ('CrimeCategory','BoundaryVersion') and n['properties']['id'] not in by_id for n in sources):
        reasons.append('new-classification-or-geography')
    return plan, {'changedValues':len(changed),'addedObservations':len(added),'reviewReasons':reasons,'synthetic':synthetic}


def save_plan(home, plan):
    validate_plan(plan)
    sequence=next(n['properties']['publicationSequence'] for n in plan['nodes'] if n['properties']['id']==MODERN_SCHEMA)
    path=Path(home)/'plans'/(plan['modernRevisionId'].split(':')[-1]+f'-{sequence}.json')
    path.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(plan,sort_keys=True,indent=2).encode()+b'\n'
    if path.exists():
        if path.read_bytes()!=payload:raise ValueError('Immutable candidate plan conflict')
    else:
        with path.open('xb') as stream:stream.write(payload)
    return path


def load_plan(path, expected=None):
    plan=json.loads(Path(path).read_text())
    validate_plan(plan)
    if expected and plan['planSha256']!=expected:raise ValueError('Candidate changed after approval')
    return plan
