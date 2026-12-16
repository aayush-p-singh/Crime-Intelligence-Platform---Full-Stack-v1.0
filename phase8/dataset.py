"""Revision-pinned, deterministic research datasets; complete reproductions stay local."""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from recovery.assets import ROOT, content_hash
from phase5.reader import OfficialReader
from phase7.queries import DEMOGRAPHIC_ACTIVE
from phase7.schema import OWNER_P7, DEMOGRAPHIC_SCHEMA_ID

LOCAL = ROOT / '.recovery-local/phase8'
VERSION = 'registered-count-exact-category-v1'
FEATURES = ['log1p(previous compatible annual registered count)']


def extract(database):
    reader = OfficialReader(database)
    active = reader.active()
    revision = active['revision']['id']
    demographic = database.run_query(DEMOGRAPHIC_ACTIVE, owner=OWNER_P7, schemaId=DEMOGRAPHIC_SCHEMA_ID)
    if len(demographic) != 1:
        raise ValueError('Accepted demographic context unavailable')
    demo = demographic[0]['revision']['id']
    result = dict(crimeRevisionId=revision, demographicRevisionId=demo,
                  observations=reader.observations(revision=revision),
                  populations=reader.population(revision=revision), categories=reader.categories(),
                  jurisdictions=reader.jurisdictions(), sources=reader.sources(revision))
    # Re-read live markers, not the request reader's pinned cache.
    if OfficialReader(database).active()['revision']['id'] != revision:
        raise ValueError('Crime selection moved during extraction; retry explicitly')
    end = database.run_query(DEMOGRAPHIC_ACTIVE, owner=OWNER_P7, schemaId=DEMOGRAPHIC_SCHEMA_ID)
    if len(end) != 1 or end[0]['revision']['id'] != demo:
        raise ValueError('Demographic selection moved during extraction')
    return result


def build(snapshot, cutoff=None):
    """Never bridge category/boundary identities or count revision copies twice."""
    obs = snapshot['observations']
    if cutoff is None:
        cutoff = max(o['referenceYear'] for o in obs)
    if type(cutoff) is not int or not 1900 <= cutoff <= 2200:
        raise ValueError('Invalid training cutoff')
    if cutoff not in {o['referenceYear'] for o in obs}:
        raise ValueError('Training cutoff must be an observed reporting period')
    revision = snapshot['crimeRevisionId']
    if any(o['revisionId'] != revision for o in obs + snapshot['populations']):
        raise ValueError('Mixed crime revision snapshot')
    if len({o['logicalKey'] for o in obs}) != len(obs):
        raise ValueError('Duplicate logical observation identity')
    categories = {c['id']: c for c in snapshot['categories']}
    jurisdictions = {j['id']: j['canonicalName'] for j in snapshot['jurisdictions']}
    if len(jurisdictions) != 36:
        raise ValueError('Expected complete 36-jurisdiction registry')
    rows = []
    for o in obs:
        if o['referenceYear'] > cutoff or o['metricType'] != 'registered_cases':
            continue
        if o['categoryId'] not in categories or o['jurisdictionId'] not in jurisdictions:
            raise ValueError('Unknown statistical definition')
        if o.get('sourceAuthority') == 'synthetic-test-only':
            raise ValueError('Synthetic observations cannot enter scientific datasets')
        value = o.get('value') if o['availability'] == 'available' else None
        if value is not None and (type(value) is not int or not math.isfinite(value) or value < 0):
            raise ValueError('Invalid registered count')
        if not o.get('boundaryId'):
            raise ValueError('Missing boundary identity')
        rows.append({k: o[k] for k in ('id', 'logicalKey', 'jurisdictionId', 'referenceYear', 'categoryId',
                                      'boundaryId', 'sourceArtifacts', 'sourceAuthority') } | {'value': value})
    rows.sort(key=lambda r: (r['categoryId'], r['jurisdictionId'], r['referenceYear']))
    if len({(r['categoryId'], r['jurisdictionId'], r['referenceYear']) for r in rows}) != len(rows):
        raise ValueError('Duplicate statistical training cell')
    payload = dict(transformationVersion=VERSION, crimeRevisionId=revision,
                   demographicRevisionId=snapshot['demographicRevisionId'], demographicFeaturesUsed=False,
                   trainingCutoff=cutoff, categories=sorted(categories.values(), key=lambda c: c['id']),
                   jurisdictions=jurisdictions, sources=sorted(snapshot['sources'], key=lambda s: s['id']),
                   rows=rows, features=FEATURES, missingPolicy='No imputation; incomplete tasks are ineligible',
                   comparabilityPolicy='Exact category and within-jurisdiction boundary identity only; no IPC/BNS conversion',
                   vintagePolicy='Retrospective chronological evaluation of current accepted revision; not genuine point-in-time vintages')
    return {'datasetSha256': content_hash(payload), 'payload': payload,
            'extractedAt': datetime.now(timezone.utc).isoformat()}


def verify(dataset):
    if content_hash(dataset['payload']) != dataset['datasetSha256']:
        raise ValueError('Dataset checksum mismatch')
    return dataset


def feature_rows(dataset):
    """Materialize lag identities separately; fold fitting still uses training rows only."""
    from phase8.models import series
    verify(dataset)
    output=[]
    for cid in sorted({r['categoryId'] for r in dataset['payload']['rows']}):
        rows=[r for r in dataset['payload']['rows'] if r['categoryId']==cid]
        try:grouped=series(rows)
        except ValueError:continue
        for values in grouped.values():
            for a,b in zip(values,values[1:]):
                output.append({'categoryId':cid,'jurisdictionId':a['jurisdictionId'],'targetYear':b['referenceYear'],
                               'featureOriginYear':a['referenceYear'],'lagObservationId':a['id'],
                               'targetObservationId':b['id'],'logLag1':math.log1p(a['value'])})
    return output


def feasibility(snapshot):
    counts = snapshot['observations']
    populations = {(o['jurisdictionId'], o['referenceYear']): o for o in snapshot['populations']}
    matrix = []
    for c in snapshot['categories']:
        for metric in sorted({o['metricType'] for o in counts if o['categoryId'] == c['id']}):
            rows = [o for o in counts if o['categoryId'] == c['id'] and o['metricType'] == metric]
            years = sorted({o['referenceYear'] for o in rows})
            compatible_pop = sum(bool((p := populations.get((o['jurisdictionId'], o['referenceYear']))))
                                 and p['availability'] == 'available' and p.get('boundaryId') == o.get('boundaryId') for o in rows)
            reasons = ['Too few comparable annual periods and independent temporal origins for release']
            if 2024 in years:
                reasons.append('One IPC/BNS-transition period; no cross-transition mapping approved')
            if metric != 'registered_cases':
                reasons.append('Not a count target; no longitudinal compatible denominator/percentage contract')
            if c.get('classificationSystem', '').startswith('retained'):
                reasons.append('Retained definitions and boundary effective dates not independently certified')
            matrix.append(dict(categoryId=c['id'], metric=metric, years=years, temporalPeriods=len(years),
                               jurisdictions=len({o['jurisdictionId'] for o in rows}), validObservations=sum(o['availability'] == 'available' for o in rows),
                               missing=sum(o['availability'] != 'available' for o in rows), compatibleTotalPopulationCells=compatible_pop,
                               denominatorNote='Total-person matches do not establish female-population rate compatibility; current population never substituted',
                               classificationCompatibility=c.get('comparabilityStatus', 'retained-unverified'),
                               boundaryCompatibility='Exact identity required within each series; effective dates remain qualified',
                               task='One-step registered-count research' if metric == 'registered_cases' else 'Excluded rate/share/percentage task',
                               evaluationOrigins=max(0, len(years)-1) if metric == 'registered_cases' else 0,
                               exclusionReasons=reasons))
    return matrix


def save(dataset, home=LOCAL):
    verify(dataset)
    path = Path(home) / 'datasets' / (dataset['datasetSha256'] + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        verify(json.loads(path.read_text(encoding='utf-8')))
    else:
        with path.open('x', encoding='utf-8') as f:
            json.dump(dataset, f, sort_keys=True, indent=2)
    return path
