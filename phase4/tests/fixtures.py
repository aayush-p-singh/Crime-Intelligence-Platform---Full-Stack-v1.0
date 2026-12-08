"""Synthetic revision/year evidence can be written ONLY to the isolated temporal-test role."""
import copy
from recovery.assets import content_hash
from phase4.plan import identity,node,edge
from phase4.schema import SCHEMA_ID


def finalize(plan):
    plan['nodes'].sort(key=lambda n:n['properties']['id']);plan['relationships'].sort(key=lambda r:r['id'])
    plan['planSha256']=content_hash({k:v for k,v in plan.items() if k!='planSha256'})
    return plan


def fixture_revision(base,*,candidate=False):
    plan=copy.deepcopy(base)
    old=base['activeRevisionId'];revision=identity('revision','synthetic-fixture','candidate' if candidate else 'complete-extra-year')
    source=identity('source','synthetic-test-only')
    if not any(n['properties']['id']==source for n in plan['nodes']):
        plan['nodes'].append(node('SourceRelease',source,artifact='synthetic-test-only/fixture.json',contentSha256=content_hash({'synthetic':True}),sourceAuthority='synthetic-test-only',provenanceStatus='synthetic-test-only',publicationDateStatus='synthetic-test-fixture',retrievalDateStatus='not-applicable',publicationDate='2099-06-01'))
    originals=[n for n in base['nodes'] if n['label'].endswith('Observation') and n['properties']['revisionId']==old]
    if candidate:originals=[n for n in originals if n['properties']['jurisdictionId']=='ci:j:0032' and n['properties']['referenceYear']==2022 and n['properties']['metricType']=='registered_cases' and n['properties'].get('categoryId')=='ci:category:ipc-sll-total']
    additions=[]
    for n in originals:
        p=copy.deepcopy(n['properties']);old_id=p['id'];p['id']=identity('observation',p['logicalKey'],revision);p['revisionId']=revision
        if p['jurisdictionId']=='ci:j:0032' and p['referenceYear']==2022 and p['metricType']=='registered_cases' and p.get('categoryId')=='ci:category:ipc-sll-total':
            p.update(value=320300,sourceAuthority='synthetic-test-only',observationMethod='synthetic-test-only',sourceArtifacts=['synthetic-test-only/fixture.json'],sourceLocator='{"fixture":"deliberately conflicting test correction"}',qualityFlags=sorted(set(p['qualityFlags']+['SYNTHETIC_TEST_ONLY'])))
        if p['jurisdictionId']=='ci:j:0032' and p['referenceYear']==2022 and p['metricType']=='share_registered_cases':
            p.update(value=14247/320300*100,sourceAuthority='synthetic-test-only',sourceArtifacts=['data/women_crime_statewise.csv','synthetic-test-only/fixture.json'],qualityFlags=sorted(set(p['qualityFlags']+['SYNTHETIC_TEST_ONLY'])))
        additions.append({'label':n['label'],'properties':p})
        for r in base['relationships']:
            if r['source']==old_id:plan['relationships'].append(edge(r['type'],p['id'],revision if r['type']=='DERIVED_FROM' else r['target']))
            if r['target']==old_id:plan['relationships'].append(edge(r['type'],r['source'],p['id']))
    if not candidate:
        template=next(n for n in additions if n['properties']['jurisdictionId']=='ci:j:0032' and n['properties']['referenceYear']==2022 and n['properties']['metricType']=='registered_cases' and n['properties'].get('categoryId')=='ci:category:ipc-sll-total')
        p=copy.deepcopy(template['properties']);p['referenceYear']=2023;p['value']=321000;p['logicalKey']=identity('metric',p['jurisdictionId'],2023,p['metricType'],p['categoryId']);p['id']=identity('observation',p['logicalKey'],revision);p['transformation']='Synthetic additional-year architecture fixture, never real post-2022 crime data';p['sourceLocator']='{"fixture":"additional year"}'
        additions.append({'label':'CrimeObservation','properties':p})
        plan['relationships'] += [edge('HAS_CRIME_OBSERVATION',p['jurisdictionId'],p['id']),edge('CLASSIFIED_AS',p['id'],p['categoryId']),edge('DERIVED_FROM',p['id'],revision),edge('APPLIES_TO_BOUNDARY',p['id'],p['boundaryId'])]
    plan['nodes']+=additions
    old_revision=next(n['properties'] for n in base['nodes'] if n['properties']['id']==old)
    props={k:copy.deepcopy(v) for k,v in old_revision.items() if k not in ('id','owner','schemaVersion')}
    props.update(logicalKeys=sorted(n['properties']['logicalKey'] for n in additions),revisionStatus='provisional' if candidate else 'reconciled',correctionDescription='SYNTHETIC TEST ONLY: conflicting 2022 value and optional extra year',datasetSha256=content_hash(additions),sourceContentSha256=content_hash({'synthetic':True}))
    plan['nodes'].append(node('DatasetRevision',revision,**props))
    source_ids={r['target'] for r in base['relationships'] if r['type']=='BELONGS_TO_RELEASE' and r['source']==old}|{source}
    plan['relationships'] += [edge('BELONGS_TO_RELEASE',revision,s) for s in sorted(source_ids)]
    if not candidate:
        plan['relationships']=[r for r in plan['relationships'] if r['type']!='HAS_ACCEPTED_REVISION']
        plan['relationships'] += [edge('HAS_ACCEPTED_REVISION',SCHEMA_ID,revision),edge('SUPERSEDES',revision,old)]
        schema=next(n['properties'] for n in plan['nodes'] if n['label']=='GraphSchema')
        schema['activeRevisionId']=revision;schema['publicationSequence']+=1;plan['activeRevisionId']=revision
    return finalize(plan),revision
