"""Year-independent graph retrieval with an explicit Phase 3 compatibility projection."""
import json
import math
from datetime import datetime
from recovery.data import normalize,EXPECTED_NAMES
from phase4.schema import OWNER,SCHEMA_ID,SCHEMA_VERSION,METRIC_UNITS
from phase4 import queries as q


class TemporalIntegrityError(RuntimeError):
    """Evidence failure, distinct from an invalid caller-supplied query filter."""


class TemporalReader:
    def __init__(self,database):self.database=database

    def run(self,query,**params):return self.database.run_query(query,owner=OWNER,**params)

    def active(self):
        rows=self.run(q.ACTIVE,schemaId=SCHEMA_ID)
        if len(rows)!=1 or rows[0]['schema']['schemaVersion']!=SCHEMA_VERSION or rows[0]['schema']['activeRevisionId']!=rows[0]['revision']['id']:
            raise TemporalIntegrityError('No complete, accepted temporal snapshot; no implicit legacy fallback')
        try:
            for p,fields in ((rows[0]['schema'],('ingestedAt','publishedAt')),(rows[0]['revision'],('ingestedAt','revisionCreatedAt'))):
                for key in fields:
                    if datetime.fromisoformat(p[key]).tzinfo is None:raise ValueError()
        except (KeyError,TypeError,ValueError):raise TemporalIntegrityError('Invalid snapshot operation timestamps') from None
        return rows[0]

    def jurisdictions(self):
        rows=[r['jurisdiction'] for r in self.run(q.JURISDICTIONS,limit=100)]
        if len(rows)!=36 or {r['canonicalName'] for r in rows}!=set(EXPECTED_NAMES):raise TemporalIntegrityError('Incomplete temporal jurisdictions')
        return rows

    def jurisdiction(self,name):
        key=normalize(name)
        rows=[r for r in self.jurisdictions() if r['canonicalName']==key or r['id']==name]
        if len(rows)!=1:raise ValueError('Unknown temporal jurisdiction')
        return rows[0]

    def revision(self,identifier=None):
        if identifier is None:return self.active()['revision']['id']
        if not isinstance(identifier,str) or not any(r['id']==identifier for r in self.revisions()):raise ValueError('Unknown revision snapshot')
        return identifier

    @staticmethod
    def period(year):
        if year is not None and (type(year) is not int or not 1900<=year<=2200):raise ValueError('Invalid reference year')
        return year

    def observations(self,name=None,*,year=None,category=None,metric=None,revision=None):
        if category is not None and category not in {c['id'] for c in self.categories()}:raise ValueError('Unsupported category')
        if metric is not None and metric not in METRIC_UNITS:raise ValueError('Unsupported metric')
        from phase6.pagination import pages, CRIME_PAGE
        rows=list(pages(self,CRIME_PAGE,revisionId=self.revision(revision),jurisdictionId=self.jurisdiction(name)['id'] if name else None,year=self.period(year),category=category,metric=metric))
        return sorted(rows,key=lambda o:(o['referenceYear'],o['jurisdictionId'],o['categoryId'],o['metricType']))

    def population(self,name=None,*,year=None,revision=None):
        from phase6.pagination import pages, POPULATION_PAGE
        rows=list(pages(self,POPULATION_PAGE,revisionId=self.revision(revision),jurisdictionId=self.jurisdiction(name)['id'] if name else None,year=self.period(year)))
        return sorted(rows,key=lambda o:(o['referenceYear'],o['jurisdictionId']))

    @staticmethod
    def valid_observation(o):
        try:
            if datetime.fromisoformat(o['ingestedAt']).tzinfo is None:raise ValueError()
            if type(o['referenceYear']) is not int or METRIC_UNITS[o['metricType']]!=o['unit']:raise ValueError()
            if o['availability']=='available':
                v=o['value']
                if type(v) not in (int,float) or not math.isfinite(v) or v<0:raise ValueError()
                if o['metricType'] in ('registered_cases','population') and type(v) is not int:raise ValueError()
                if o['unit']=='percent' and v>100:raise ValueError()
            elif o['availability']!='unavailable' or 'value' in o:raise ValueError()
        except (KeyError,TypeError,ValueError):raise TemporalIntegrityError('Invalid stored observation metadata/type') from None
        return o

    def periods(self,**filters):return sorted({r['referenceYear'] for r in self.observations(**filters)})

    def categories(self):
        from phase6.pagination import collection,CATEGORY_PAGE
        return collection(self,CATEGORY_PAGE)

    def sources(self,revision=None):
        from phase6.pagination import collection,SOURCE_PAGE
        return collection(self,SOURCE_PAGE,revisionId=self.revision(revision))

    def compare(self,first,second,*,year,category='ci:category:ipc-sll-total',metric='registered_cases',revision=None):
        if self.jurisdiction(first)['id']==self.jurisdiction(second)['id']:raise ValueError('Distinct jurisdictions required')
        result=[]
        for name in (first,second):
            rows=self.observations(name,year=year,category=category,metric=metric,revision=revision)
            if len(rows)>1:raise ValueError('Duplicate analytical value')
            result.append({'jurisdiction':self.jurisdiction(name),'referenceYear':year,'observation':rows[0] if rows else None,'value':rows[0].get('value') if rows else None})
        return result

    def trend(self,name,*,category='ci:category:ipc-sll-total',revision=None):
        from services.analytics import growth
        rows=self.observations(name,category=category,metric='registered_cases',revision=revision)
        history=[{'year':r['referenceYear'],'value':r.get('value'),'unit':r['unit']} for r in rows]
        return {'history':history,'yearOverYear':[{'fromYear':a['year'],'toYear':b['year'],'percent':growth(b['value'],a['value'])} for a,b in zip(history,history[1:])]}

    def derived_rate(self,name,*,year,population_year=None):
        from services.analytics import compatible_rate
        population_year=year if population_year is None else population_year
        crime=self.observations(name,year=year,metric='registered_cases',category='ci:category:ipc-sll-total')
        population=self.population(name,year=population_year)
        if len(crime)!=1 or len(population)!=1:return None
        a,b=crime[0],population[0]
        return compatible_rate(a.get('value'),b.get('value'),crime_year=year,population_year=population_year,boundary_compatible=bool(a.get('boundaryId')) and a.get('boundaryId')==b.get('boundaryId'))

    def revisions(self):
        active=self.active()['revision']['id']
        from phase6.pagination import collection,REVISION_PAGE
        return [{**r,'currentlyAccepted':r['id']==active} for r in sorted(collection(self,REVISION_PAGE),key=lambda r:(r['revisionCreatedAt'],r['id']))]

    def lineage(self,identifier):
        if not isinstance(identifier,str) or len(identifier)>200:raise ValueError('Invalid observation identity')
        rows=self.run(q.LINEAGE,id=identifier,limit=16)
        if not rows:raise ValueError('Observation lineage unavailable')
        if len(rows)!=len(set(rows[0]['observation']['sourceArtifacts'])):raise TemporalIntegrityError('Observation source lineage is incomplete')
        return {'observation':rows[0]['observation'],'revision':rows[0]['revision'],'sources':[r['source'] for r in rows],'sourceUrls':[],'publicationDate':None,'notice':'Retained artifact lineage; publication/retrieval dates and official URLs are not independently verified'}

    def boundaries(self,name):return [r['boundary'] for r in self.run(q.BOUNDARIES,jurisdictionId=self.jurisdiction(name)['id'],limit=8)]

    def compatibility_states(self,reference_year=2022,history_years=(2020,2021,2022)):
        """Fixed fields exist only in the compatibility response, never on new graph nodes."""
        snapshot=self.active();revision=snapshot['revision']
        crime=[o for year in sorted(set(history_years)|{reference_year}) for o in self.observations(year=year)]
        population=[o for year in sorted({2011,reference_year}) for o in self.population(year=year)]
        if reference_year==2022 and history_years==(2020,2021,2022) and sorted(o['logicalKey'] for o in crime+population)!=snapshot['schema']['compatibilityLogicalKeys']:raise TemporalIntegrityError('Accepted compatibility snapshot coverage is incomplete')
        indexed={(o['jurisdictionId'],o['referenceYear'],o['metricType'],o['categoryId']):o for o in crime}
        pops={(o['jurisdictionId'],o['referenceYear']):o for o in population}
        if len(indexed)!=len(crime) or len(pops)!=len(population):raise TemporalIntegrityError('Duplicate active statistical observations')
        output=[]
        for j in self.jurisdictions():
            identifier=j['id'];raw={'name':j['canonicalName'],'dataQuality':j['qualityFlags'],'recoveryContentSha256':revision['sourceContentSha256']}
            def get(year,metric,category='ci:category:ipc-sll-total'):
                o=indexed.get((identifier,year,metric,category))
                if o is None:raise TemporalIntegrityError('Incomplete accepted crime snapshot')
                return o.get('value') if o['availability']=='available' else None
            for year in history_years:raw[f'crime{year}']=get(year,'registered_cases')
            raw['totalCrime']=get(reference_year,'registered_cases')
            raw['crimeRate']=get(reference_year,'published_crime_rate')
            raw['chargesheetRate']=get(reference_year,'chargesheet_rate')
            raw['womenCrime']=get(reference_year,'registered_cases','ci:category:women-crime')
            raw['womenCrimePercent']=get(reference_year,'share_registered_cases','ci:category:women-crime')
            for year in (2011,reference_year):
                o=pops.get((identifier,year))
                if o is None:raise TemporalIntegrityError('Missing population availability record')
                if o['availability']=='available':raw[f'population{year}Persons' if year!=2011 else 'population2011']=o['value']
            projection=pops[(identifier,reference_year)]
            if projection['availability']=='available':raw[f'population{reference_year}']=projection['originalValue']
            if raw.get('population2011') and 'CENSUS_2011_BOUNDARY_INCOMPATIBLE_WITH_2022' not in raw['dataQuality']:
                raw['crimePer100k']=raw['totalCrime']/raw['population2011']*100000  # Qualified legacy diagnostic only.
            output.append(raw)
        return output

    def graph(self,name):
        j=self.jurisdiction(name);revision=self.active()['revision']['id']
        observations=self.observations(name);population=self.population(name);boundaries=self.boundaries(name)
        ids={j['id'],revision,*[o['id'] for o in observations+population],*[b['id'] for b in boundaries],*[o['categoryId'] for o in observations]}
        ids.update(r['id'] for r in self.run(q.GRAPH_SOURCES,revisionId=revision,limit=16))
        if len(ids)>80:raise ValueError('Graph neighborhood exceeds safe bound')
        rows=self.run(q.GRAPH_NODES,ids=sorted(ids),limit=80)
        nodes=[]
        for row in rows:
            p=row['node'];label=next(k for k in row['labels'] if k!='TemporalEntity')
            title=p.get('canonicalName') or p.get('title') or (f"{p.get('referenceYear','')} {p.get('metricType','')}".strip() if label.endswith('Observation') else label)
            nodes.append({**p,'id':p['id'],'label':title,'group':label,'type':label,'value':p.get('value')})
        links=self.run(q.GRAPH_EDGES,ids=sorted(ids),limit=200)
        if len(nodes)!=len(ids) or len(links)>=200:raise ValueError('Incomplete or excessive graph neighborhood')
        return {'nodes':nodes,'links':links,'persistedRelationshipCount':len(links),'scope':'selected-jurisdiction accepted-revision neighborhood','readerMode':'temporal','schemaVersion':SCHEMA_VERSION,'revisionId':revision,'notice':f"{len(nodes)} persisted statistical/provenance entities and {len(links)} actual relationships in this bounded neighborhood. These links do not imply causation or criminal networks."}
