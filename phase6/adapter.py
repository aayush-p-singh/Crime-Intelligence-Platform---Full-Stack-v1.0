"""Reuse the NCRB extractor and its reconciliation, retain source-restricted bytes locally."""
import copy
import json
from phase4.plan import node, identity
from phase5.extraction import extract
from phase5.revisions import compare_normalized


def extract_collection(entries, store):
    return extract(persist=False,entries=entries,store=store)


def observations(base, bundle, entries, registry):
    """Project recognized source cells into the existing validated observation contract."""
    categories={n['properties']['id']:n['properties'] for n in base['nodes'] if n['label']=='CrimeCategory'}
    templates={}
    current=[n for n in base['nodes'] if n['label'].endswith('Observation') and n['properties']['revisionId']==base['modernRevisionId']]
    for n in current:
        p=n['properties'];family=categories.get(p.get('categoryId'),{}).get('family')
        if family and (family,p['metricType'],p['jurisdictionId']) not in templates or p.get('referenceYear')==2024 and family:
            templates[(family,p['metricType'],p['jurisdictionId'])]=n
    source_nodes=[];source_map={s['id']:s for s in entries}
    for s in entries:
        source_nodes.append(node('SourceRelease',identity('source','sha256:'+s['sha256'],s['sha256']),
            artifact='sha256:'+s['sha256'],contentSha256=s['sha256'],sourceAuthority='government-source',
            provenanceStatus='official-download-table-verified',publicationDateStatus='unknown',retrievalDateStatus='verified',
            retrievedAt=s['retrievedAt'],title=s['title'],publisher=s['publisher'],url=s['url'],table=s['table'],
            redistributionStatus='owner-local-permission-not-established'))
    # Existing immutable releases keep their original properties, including old optional metadata.
    existing={n['properties']['id']:n for n in base['nodes']}
    source_nodes=[existing.get(n['properties']['id'],n) for n in source_nodes]
    updates=[];new_categories={}
    def observation(family,row,year,metric,value,column):
        n=copy.deepcopy(templates[(family,metric,row['jurisdictionId'])]);p=n['properties']
        candidates=[o for o in current if o['properties'].get('referenceYear')==year and o['properties'].get('categoryId') in categories and categories[o['properties']['categoryId']].get('family')==family and o['properties']['jurisdictionId']==row['jurisdictionId'] and o['properties']['metricType']==metric]
        if candidates:
            p=copy.deepcopy(candidates[0]['properties']);n['properties']=p
        else:
            compatible=[c for c in [*categories.values(),*[n['properties'] for n in new_categories.values()]]
                        if c.get('family')==family and c.get('classificationVersion')==registry['classification'] and c.get('classificationSystem')==registry['classification']]
            if len(compatible)>1:raise ValueError('Ambiguous reviewed classification definition')
            if compatible:cid=compatible[0]['id']
            else:
                cid=f'ci:category:official-{family}-{registry["classification"].lower()}-{year}'
                definition=copy.deepcopy(categories[p['categoryId']]);definition.update(id=cid,classificationSystem=registry['classification'],classificationVersion=registry['classification'],comparabilityStatus='reviewed-definition-required')
                new_categories[cid]={'label':'CrimeCategory','properties':definition}
            p['categoryId']=cid
        p.update(referenceYear=year,sourceArtifacts=['sha256:'+source_map[family]['sha256']],sourceLocator=json.dumps({**row['locator'],'column':column},sort_keys=True))
        p['logicalKey']=identity('metric',p['jurisdictionId'],year,metric,p['categoryId'])
        p['availability']='available' if value is not None else 'unavailable'
        p.pop('value',None);p.pop('unavailableReason',None)
        if value is None:p['unavailableReason']='Source missing marker; never zero-filled'
        else:p['value']=value
        if family=='women':p['denominatorReferenceYear']=year
        updates.append(n)
    for family,table in bundle.items():
        if family=='national':continue
        years=source_map[family]['reportingYears']
        for row in table['rows']:
            values=row['values'];width=len(values);offset=width-3
            for col,year in enumerate(years):
                observation(family,row,year,'registered_cases',values[4 if col==2 and width==8 else col],str(year))
            for metric,col in [('published_crime_rate',offset+1),('chargesheet_rate',offset+2)]:
                observation(family,row,years[-1],metric,values[col],col+1)
                if family=='women':
                    if values[offset] is None:updates[-1]['properties'].pop('denominatorOriginalValue',None)
                    else:updates[-1]['properties']['denominatorOriginalValue']=values[offset]
            if family=='total':
                old=next(o for o in current if o['label']=='PopulationObservation' and o['properties']['referenceYear']==2024 and o['properties']['jurisdictionId']==row['jurisdictionId'])
                n=copy.deepcopy(old);p=n['properties'];p.update(referenceYear=years[-1],sourceArtifacts=['sha256:'+source_map[family]['sha256']],sourceLocator=json.dumps({**row['locator'],'column':'projected population lakh'},sort_keys=True))
                if values[offset] is None:
                    p.pop('value',None);p.pop('originalValue',None)
                    p.update(availability='unavailable',unavailableReason='Source population denominator unavailable; never inferred')
                else:
                    p.pop('unavailableReason',None)
                    p.update(availability='available',value=int(round(values[offset]*100000)),originalValue=values[offset])
                p['logicalKey']=identity('metric',p['jurisdictionId'],years[-1],'population','population');updates.append(n)
            if family=='ipc-bns' and width==8:
                for component,col in [('ipc-component',2),('bns-component',3)]:
                    s=source_map[family];source_map[component]=s
                    observation(component,row,years[-1],'registered_cases',values[col],component)
    source_nodes.extend(new_categories.values())
    return updates,source_nodes
