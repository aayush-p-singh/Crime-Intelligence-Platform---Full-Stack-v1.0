"""Selected-year analytics over an explicitly published official snapshot."""
import json
import re
from datetime import datetime, timezone

from api_errors import APIError
from phase4.reader import TemporalReader, TemporalIntegrityError
from phase4 import queries as q
from phase4.schema import OWNER
from phase5.plan import MODERN_SCHEMA, category
from recovery.data import normalize

TRANSITION = '2024 contains both IPC and BNS registrations. Categories are not directly comparable across the statutory transition; no conversion or unqualified year-over-year trend is inferred.'
LIMITS = ['Registered FIR cases are not all crime incidence or victim counts.', TRANSITION,
          '2020-2022 compatibility values retain repository provenance; official additional observations retain separate category identities.',
          'Publication date is unresolved; retrieval and ingestion timestamps do not establish a current/live crime period.',
          'Population values are rounded official projections; exact reproduction of published rates is not expected.']


class OfficialReader(TemporalReader):
    def __init__(self, database):
        super().__init__(database)
        self._accepted = None

    def active(self):
        if self._accepted is None:self._accepted = super().active()
        return self._accepted

    def run(self, query, **params):
        if query == q.ACTIVE:
            params['schemaId'] = MODERN_SCHEMA
        return super().run(query, **params)

    def trend(self, name, *, category='ci:category:ipc-sll-total', revision=None):
        if category != 'ci:category:ipc-sll-total':
            result = super().trend(name, category=category, revision=revision)
            result['comparability'] = 'Within the explicitly selected versioned category only'
            return result
        all_rows = self.observations(name, metric='registered_cases', revision=revision)
        families={c['id']:c.get('family') for c in self.categories()}
        rows = [o for o in all_rows if (o['categoryId']=='ci:category:ipc-sll-total' if o['referenceYear']<=2022 else families.get(o['categoryId'])=='total')]
        rows.sort(key=lambda o:o['referenceYear'])
        history = [{'year':o['referenceYear'], 'value':o.get('value'), 'unit':o['unit']} for o in rows]
        from services.analytics import growth
        return {'history':history, 'yearOverYear':[{'fromYear':a['year'], 'toYear':b['year'], 'percent':None if b['year']==2024 else growth(b['value'],a['value']), 'comparability':'not-directly-comparable' if b['year']==2024 else 'qualified'} for a,b in zip(history,history[1:])], 'limitations':LIMITS}

    def lineage(self, identifier):
        result = super().lineage(identifier)
        result.update(sourceUrls=[s['url'] for s in result['sources'] if s.get('url')],
                      notice='Official sources where indicated; retained historical inputs remain separately qualified. Publication date unavailable.')
        return result


OFFICIAL_MARKER = 'MATCH (s:GraphSchema {id:$schemaId,owner:$owner}) RETURN properties(s) AS schema'


def published(database):
    return database.run_query(OFFICIAL_MARKER, owner=OWNER, schemaId=MODERN_SCHEMA)


class ModernAnalytics:
    def __init__(self, analytics, year=None):
        self.analytics = analytics
        self.reader = OfficialReader(analytics.database)
        self.year = year
        self._observations = None
        self._categories = None

    def observations(self):
        if self._observations is None:
            self._observations = self.reader.observations()
        return self._observations

    def categories(self):
        if self._categories is None:
            self._categories = self.reader.categories()
        return self._categories

    def years(self):
        primary_categories = {'ci:category:ipc-sll-total'} | {c['id'] for c in self.categories() if c.get('family') == 'total'}
        return sorted({o['referenceYear'] for o in self.observations() if o['metricType'] == 'registered_cases' and o['categoryId'] in primary_categories})

    def selected_year(self):
        year = self.year
        if year is None:
            from flask import has_request_context, request
            if has_request_context() and 'year' in request.args:
                text = request.args['year']
                if not re.fullmatch(r'\d{4}', text):
                    raise APIError('INVALID_YEAR', 'Choose an available integer reporting year.')
                year = int(text)
        years = self.years()
        if year is None:
            year = max(years)
        if type(year) is not int or year not in years:
            raise APIError('YEAR_UNAVAILABLE', 'Requested reporting year is not published.', 404)
        return year

    def category_for(self, family, year):
        if year <= 2022 and family in ('total', 'women'):
            return 'ci:category:ipc-sll-total' if family == 'total' else 'ci:category:women-crime'
        if not hasattr(self,'_category_by_period_family'):
            families={c['id']:c.get('family') for c in self.categories()}
            self._category_by_period_family={}
            for o in self.observations():
                self._category_by_period_family.setdefault((families.get(o['categoryId']),o['referenceYear']),set()).add(o['categoryId'])
        candidates=self._category_by_period_family.get((family,year),set())
        if len(candidates)>1:raise TemporalIntegrityError('Ambiguous category definition in accepted period')
        return next(iter(candidates)) if candidates else category(family, year)

    def states(self):
        year = self.selected_year()
        years = self.years()
        # Historical compatibility is computed against the preserved marker so
        # historical APIs/model fields do not silently acquire newer inputs.
        old = {r['name']: self.analytics.serialize(r) for r in TemporalReader(self.analytics.database).compatibility_states()}
        active = self.reader.active()
        observations = self.observations()
        all_populations = self.reader.population()
        if sorted(o['logicalKey'] for o in observations + all_populations) != active['revision']['logicalKeys']:
            raise TemporalIntegrityError('Published snapshot coverage differs from its accepted manifest')
        populations = [o for o in all_populations if o['referenceYear'] == year]
        indexed = {(o['jurisdictionId'], o['referenceYear'], o['categoryId'], o['metricType']): o for o in observations}
        if len(indexed) != len(observations):
            raise TemporalIntegrityError('Duplicate accepted observations')
        population = {o['jurisdictionId']: o for o in populations}
        if len(population) != len(populations):
            raise TemporalIntegrityError('Duplicate population observations')
        rows = []
        for j in self.reader.jurisdictions():
            row = old[j['canonicalName']].copy()
            def obs(y, family, metric='registered_cases'):
                return indexed.get((j['id'], y, self.category_for(family, y), metric))
            def value(y, family, metric='registered_cases'):
                o = obs(y, family, metric)
                return o.get('value') if o else None
            total = obs(year, 'total')
            if total is None or total['availability'] != 'available':
                raise TemporalIntegrityError('Missing accepted primary count coverage')
            p = population.get(j['id'])
            history = [{'name': str(y), 'year': y, 'value': value(y, 'total'), 'unit': 'registered cases',
                        'comparability': 'not-directly-comparable' if y == 2024 else 'qualified'} for y in years]
            row.update(totalCrime=total['value'], womenCrime=value(year, 'women'), cyberCrime=value(year, 'cyber'),
                       crimeRate=value(year, 'total', 'published_crime_rate'), chargesheetRate=value(year, 'total', 'chargesheet_rate'),
                       referenceYear=year, referenceYears=years, history=history, yearOverYear=[],
                       populationPersons=p.get('value') if p else None, populationOriginalValue=p.get('originalValue') if p else None,
                       populationReferenceYear=year, populationOriginalUnit=p.get('originalUnit') if p else None,
                       source=('Controlled isolated synthetic fixture; not actual official data' if total['sourceAuthority']=='synthetic-test-only' else f'NCRB official accepted tables, reporting year {year}') if year > 2022 else row['source'],
                       sourceCertified=total['sourceAuthority'] == 'government-source', sourceRevision=active['revision']['id'],
                       selectedCategoryId=total['categoryId'], limitations=LIMITS,
                       inheritedHistoricalQuality=row['quality'],
                       quality=sorted(set(total['qualityFlags'] + ((['SOURCE_VERIFIED_OFFICIAL_NCRB'] if total['sourceAuthority']=='government-source' else []) + [flag for flag in row['quality'] if 'CENSUS' in flag] if year > 2022 else row['quality']))),
                       sourceObservationId=total['id'])
            row['availability'] = {**row['availability'], **{k: row[k] is not None for k in ('totalCrime', 'womenCrime', 'cyberCrime', 'crimeRate', 'chargesheetRate', 'populationPersons')}}
            rows.append(row)
        return rows

    def aggregate(self, rows, expected=36):
        year = self.selected_year()
        def total(key):
            values = [r.get(key) for r in rows]
            return sum(values) if values and all(v is not None for v in values) else None
        history = [{'name': str(y), 'year': y, 'value': sum(next(h['value'] for h in r['history'] if h['year'] == y) for r in rows), 'unit': 'registered cases'} for y in self.years()]
        cases, persons = total('totalCrime'), total('populationPersons')
        return {'totalCrime': cases, 'totalWomenCrime': total('womenCrime'), 'totalCyberCrime': total('cyberCrime'),
                'referenceYear': year, 'history': history, 'combinedHistoricalCrime': None,
                'derivedCrimeRate': cases / persons * 100000 if cases is not None and persons else None,
                'populationPersons': persons, 'population2022Persons': total('population2022Persons'),
                'averageCrimeRate': None, 'averageChargesheetRate': None,
                'coverage': {'jurisdictions': len(rows), 'expected': expected, 'complete': len(rows) == expected,
                             'available': {k: sum(r.get(k) is not None for r in rows) for k in ('totalCrime', 'womenCrime', 'cyberCrime', 'populationPersons')}},
                'source': 'Selected-year evidence; retained historical baseline plus verified NCRB official tables',
                'limitations': LIMITS, 'metricNotes': {'derivedCrimeRate': 'Selected-year registered cases / matching-year rounded total population projection; published rate remains separate.', 'combinedHistoricalCrime': 'Suppressed across incompatible statutory periods.'}}

    def national(self):
        return self.aggregate(self.states())

    def report(self, names=None):
        rows = self.states()
        if names is not None:
            wanted = [normalize(n) for n in names]
            if len(wanted) not in (1, 2) or len(set(wanted)) != len(wanted) or any(n not in {r['name'] for r in rows} for n in wanted):
                raise APIError('INVALID_REPORT_SCOPE', 'Select one or two known distinct jurisdictions.')
            rows = [next(r for r in rows if r['name'] == n) for n in wanted]
        meta = self.metadata()
        return {'schemaVersion': 1, 'scope': 'National' if names is None else ' / '.join(r['name'] for r in rows),
                'generatedAt': datetime.now(timezone.utc).isoformat(), 'referencePeriod': str(self.selected_year()),
                'metrics': self.aggregate(rows, 36 if names is None else len(rows)), 'states': rows,
                'source': ('Controlled isolated synthetic fixture; not actual official data' if any('SYNTHETIC_TEST_ONLY' in r['quality'] for r in rows) else 'NCRB official accepted tables; retained repository baseline for 2020-2022'),
                'sourceUrls': [s['url'] for s in meta['sources'] if s.get('url')], 'limitations': LIMITS,
                'populationDenominator': 'Matching reporting-year projected population only where available. Women rates use female denominators. Census 2011 is not a substitute.',
                'sourceMetadata': meta['sources'], 'datasetRevision': meta['acceptedRevisionId']}

    def metadata(self):
        from phase6.engine import status as cade_status
        active = self.reader.active()
        rows = self.observations()
        revision = active['revision']['id']
        sources = self.reader.sources(revision)
        # Explicit public allowlist: never return private storage/configuration paths.
        public_sources = [{k: r[k] for k in ('id', 'title', 'url', 'publisher', 'contentSha256', 'sourceAuthority', 'provenanceStatus', 'retrievedAt', 'publicationDateStatus', 'table') if k in r} for r in sources]
        synchronization=cade_status()
        synchronization['lastAcceptedPublication']=active['schema']['publishedAt']
        synchronization['lastSuccessfulIngestion']=synchronization['lastSuccessfulIngestion'] or active['revision']['ingestedAt']
        return {'availableYears': self.years(), 'latestAcceptedYear': max(self.years()), 'yearSelectionSupported':True, 'acceptedRevisionId': revision,
                'syntheticTestData':any(o['sourceAuthority']=='synthetic-test-only' for o in rows),
                'categories': self.categories(), 'sources': public_sources,
                'coverage': [{'categoryId': cid, 'metric': metric, 'years': sorted({o['referenceYear'] for o in rows if o['categoryId'] == cid and o['metricType'] == metric}), 'jurisdictions': len({o['jurisdictionId'] for o in rows if o['categoryId'] == cid and o['metricType'] == metric})} for cid, metric in sorted({(o['categoryId'], o['metricType']) for o in rows})],
                'publicationDate': None, 'ingestedAt': active['revision']['ingestedAt'], 'publishedAt': active['schema']['publishedAt'],
                'datasetFreshness': 'annual-reporting-period; not-live', 'sourceVerification': 'official sources separately qualified from retained inputs',
                'limitations': LIMITS, 'synchronization':synchronization}

    def graph(self, name, category_id=None):
        year = self.selected_year(); j = self.reader.jurisdiction(name)
        observations = self.reader.observations(name, year=year, category=category_id)
        # Keep all query results bounded even as categories/years grow.
        observations = observations[:30]
        pops = self.reader.population(name, year=year)
        revision = self.reader.active()['revision']['id']
        ids = {j['id'], revision, *[o['id'] for o in observations + pops], *[o['categoryId'] for o in observations]}
        ids.update(o['boundaryId'] for o in observations + pops if o.get('boundaryId'))
        artifacts={a for o in observations+pops for a in o['sourceArtifacts']}
        ids.update(r['id'] for r in self.reader.sources(revision) if r['artifact'] in artifacts)
        nodes = self.reader.run(q.GRAPH_NODES, ids=sorted(ids), limit=80)
        links = self.reader.run(q.GRAPH_EDGES, ids=sorted(ids), limit=200)
        if len(nodes) != len(ids) or len(links) >= 200:
            raise TemporalIntegrityError('Incomplete or excessive graph neighborhood')
        return {'nodes': [{**r['node'], 'label': r['node'].get('canonicalName') or r['node'].get('title') or f"{r['node'].get('referenceYear', '')} {r['node'].get('metricType', r['labels'][0])}", 'group': next(l for l in r['labels'] if l != 'TemporalEntity'), 'type': next(l for l in r['labels'] if l != 'TemporalEntity')} for r in nodes],
                'links': links, 'persistedRelationshipCount': len(links), 'referenceYear': year, 'revisionId': revision, 'readerMode': 'temporal',
                'notice': f'{len(nodes)} persisted statistical/provenance entities and {len(links)} actual relationships. Selected reporting year {year}; links do not imply causation.'}
