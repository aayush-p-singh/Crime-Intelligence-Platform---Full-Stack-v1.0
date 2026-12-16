"""Read-only, bounded forecast retrieval; request paths never fit or promote models."""
import time
from api_errors import APIError
from phase5.reader import OfficialReader, TRANSITION
from phase8.registry import Registry
from phase8.models import predict

TARGETS={'total':'Aggregate registered crimes','women':'Crimes against women','cyber':'Cybercrime',
         'ipc-bns':'IPC/BNS registered cases','sll':'SLL registered cases'}
LIMITATIONS=['Registered crimes are reported cases, not total actual crime incidence.',TRANSITION,
             'At most five core annual periods; exact versioned targets have one to three periods.',
             'Historical corrected revisions are not genuine point-in-time evaluation.',
             'No calibrated uncertainty or validated automatic model promotion.']


class ForecastService:
    def __init__(self,database,registry=None):
        self.database=database;self.registry=registry or Registry()

    def result(self,target='total',scope='national',year=None):
        start=time.perf_counter()
        if target not in TARGETS or not isinstance(scope,str) or len(scope)>100:
            raise APIError('INVALID_FORECAST_TARGET','Choose a supported aggregate target and jurisdiction.')
        reader=OfficialReader(self.database);revision=reader.active()['revision']['id']
        jurisdictions=reader.jurisdictions()
        if scope!='national':
            matched=[j for j in jurisdictions if j['canonicalName']==scope or j['id']==scope]
            if len(matched)!=1:raise APIError('INVALID_FORECAST_SCOPE','Choose a known jurisdiction.')
            jid=matched[0]['id'];scope=matched[0]['canonicalName']
        else:jid=None
        definitions=reader.categories();retained={'ci:category:ipc-sll-total':'total','ci:category:women-crime':'women'}
        family={c['id']:c.get('family',retained.get(c['id'])) for c in definitions}
        observations=reader.observations(metric='registered_cases',revision=revision)
        latest=max(o['referenceYear'] for o in observations)
        if year is not None and (type(year) is not int or year!=latest+1):
            raise APIError('UNSUPPORTED_FORECAST_HORIZON',f'Only the next reporting period after {latest} may be requested; no live calendar estimate.')
        year=latest+1
        candidates=[o for o in observations if family.get(o['categoryId'])==target and o['referenceYear']==latest]
        categories={o['categoryId'] for o in candidates}
        if len(categories)!=1:raise APIError('FORECAST_DEFINITION_UNAVAILABLE','One exact current metric definition is required.',503)
        category=next(iter(categories))
        # Display historical definitions separately; prefer official evidence in overlapping 2022.
        history=[]
        for y in sorted({o['referenceYear'] for o in observations if family.get(o['categoryId'])==target}):
            rows=[o for o in observations if o['referenceYear']==y and family.get(o['categoryId'])==target]
            official=[o for o in rows if o['sourceAuthority']=='government-source']
            if official:rows=official
            if jid:rows=[o for o in rows if o['jurisdictionId']==jid]
            expected=1 if jid else 36
            complete=len(rows)==expected and len({o['jurisdictionId'] for o in rows})==expected and all(o['availability']=='available' for o in rows)
            history.append({'year':y,'value':sum(o['value'] for o in rows) if complete else None,
                            'categoryId':rows[0]['categoryId'] if rows else None,
                            'comparability':'classification-transition' if y==2024 else 'qualified-within-definition'})
        result=dict(availability='unavailable',target=target,targetMetric=TARGETS[target],geographicScope=scope,
                    unit='registered-cases',lastObservedYear=latest,forecastOrigin=latest,targetPeriod=year,forecastHorizon=1,
                    pointEstimate=None,uncertainty={'available':False,'reason':'Insufficient independent temporal calibration origins.'},
                    modelId=None,method=None,trainingCutoff=None,evaluationStatus='no-approved-eligible-model',
                    categoryId=category,crimeRevisionId=revision,demographicRevisionId=None,demographicFeaturesUsed=False,
                    historicalCoverage=history,baselineComparison=[],limitations=LIMITATIONS,
                    modelGeneratedAt=None,reasons=['insufficient-comparable-periods','insufficient-temporal-origins','unvalidated-post-transition-regime'])
        try:
            index=self.registry.entries()
            candidates=[(i,e) for i,e in index['models'].items() if e['status'] not in ('retired','rejected') and family.get(e['categoryId'])==target]
            if len(candidates)>128:
                raise ValueError('Registry read budget exceeded')
            for identifier,entry in candidates:
                artifact=self.registry.load(identifier);m=artifact['manifest']
                if family.get(m['categoryId'])!=target or self.registry.stale(artifact,revision):continue
                ev=m['evaluation']
                result['baselineComparison'].append({'method':m['model']['method'],'categoryId':m['categoryId'],
                                                     'trainingCutoff':m['model']['trainingCutoff'],'temporalOrigins':ev['temporalOrigins'],
                                                     'metrics':ev['aggregate'],'baselineRelativeWapeImprovement':ev['baselineRelativeWapeImprovement'],
                                                     'eligible':ev['eligibility']['eligible']})
            identifier=index['active'].get(category)
            if identifier:
                artifact=self.registry.load(identifier);m=artifact['manifest']
                if index['models'][identifier]['status']!='approved' or not self.registry.releasable(artifact):
                    raise ValueError('Invalid approved model state')
                if self.registry.stale(artifact,revision) or m['model']['trainingCutoff']!=latest:
                    result.update(evaluationStatus='stale-reevaluation-required',reasons=['changed-accepted-revision-or-cutoff'])
                else:
                    values=predict(m['model'],year)
                    if set(values)!={j['id'] for j in jurisdictions}:raise ValueError('Incomplete national coverage')
                    result.update(availability='available',pointEstimate=values[jid] if jid else sum(values.values()),
                                  modelId=identifier,method=m['model']['method'],trainingCutoff=latest,
                                  modelGeneratedAt=artifact['trainedAt'],evaluationStatus='approved-eligible',reasons=[])
        except (ValueError,KeyError,OSError,TypeError):
            raise APIError('FORECAST_ARTIFACT_INVALID','Local forecast artifacts are unavailable or failed verification.',503) from None
        result['latencyMilliseconds']=round((time.perf_counter()-start)*1000,3)
        return result
