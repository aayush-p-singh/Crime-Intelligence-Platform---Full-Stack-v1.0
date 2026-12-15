"""Additive Phase 4-compatible accepted snapshot; originals are never rewritten."""
import copy
import json
from pathlib import Path

from recovery.assets import ROOT, content_hash, sha256
from phase4.plan import build_plan as historical_plan, node, edge, identity, validate_plan

MODERN_SCHEMA = 'ci:official-data-schema'
VERSION = 'ncrb-summary-pdf-v1'


def category(family, year):
    return 'ci:category:official-' + family + ('-ipc-bns-2024' if year == 2024 else '-ipc-sll-2022-2023')


def build_plan():
    baseline = historical_plan()
    plan = copy.deepcopy(baseline)
    manifest = json.loads((ROOT / 'phase5/manifests/normalized.json').read_text(encoding='utf-8'))
    path = ROOT / '.recovery-local/phase5/normalized/official.json'
    if sha256(path) != manifest['sha256']:
        raise ValueError('Normalized file checksum mismatch')
    from phase5.extraction import extract
    data = extract(persist=False)  # Re-extract and reconcile the protected source bytes, not caller JSON.
    if content_hash(data) != manifest['contentSha256']:
        raise ValueError('Normalized data differs from fresh verified extraction')
    acquisitions = json.loads((ROOT / 'phase5/manifests/acquisition.json').read_text(encoding='utf-8'))
    from phase5.acquisition import trusted, signature, STORE
    registered = {s['id']:s for s in json.loads((ROOT / 'phase5/manifests/sources.json').read_text(encoding='utf-8'))}
    for source in acquisitions:
        if source['status'] != 'downloaded':
            raise ValueError('Required registered source was not acquired')
        expected = registered.get(source['id'])
        if not expected or any(source.get(k) != expected.get(k) for k in ('url','format','publisher','table','reportingYears')):
            raise ValueError('Acquisition metadata differs from reviewed source registration')
        trusted(source['url'])
        artifact = STORE / (source['sha256'] + '.' + source['format'])
        if sha256(artifact) != source['sha256']:
            raise ValueError('Source artifact checksum mismatch')
        signature(artifact.read_bytes(), source['format'])
    revision = identity('revision', baseline['activeRevisionId'], manifest['contentSha256'], VERSION)
    nodes, edges = plan['nodes'], plan['relationships']
    sources = {}
    for s in acquisitions:
        if s['status'] != 'downloaded':
            continue
        artifact = 'sha256:' + s['sha256']
        identifier = identity('source', artifact, s['sha256'])
        sources[s['id']] = s
        nodes.append(node('SourceRelease', identifier, artifact=artifact, contentSha256=s['sha256'],
                          sourceAuthority='government-source', provenanceStatus='official-download-table-verified',
                          publicationDateStatus='unknown', retrievalDateStatus='verified', retrievedAt=s['retrievedAt'],
                          title=s['title'], publisher=s['publisher'], url=s['url'], table=s['table'],
                          redistributionStatus='owner-local-permission-not-established'))
        edges.append(edge('BELONGS_TO_RELEASE', revision, identifier))
    # A complete new snapshot contains exact copies of historical values with new
    # observation identities; original revision/nodes/edges remain untouched.
    old_revision = baseline['activeRevisionId']
    for e in baseline['relationships']:
        if e['type'] == 'BELONGS_TO_RELEASE':
            edges.append(edge('BELONGS_TO_RELEASE', revision, e['target']))
    old = [n for n in baseline['nodes'] if n['label'].endswith('Observation')]
    for n in old:
        p = copy.deepcopy(n['properties']); previous = p['id']
        p['revisionId'] = revision
        p['id'] = identity('observation', p['logicalKey'], revision)
        p['retainedFromRevisionId'] = old_revision
        nodes.append({'label': n['label'], 'properties': p})
        for e in baseline['relationships']:
            if e['source'] == previous:
                edges.append(edge(e['type'], p['id'], revision if e['type'] == 'DERIVED_FROM' else e['target']))
            elif e['target'] == previous:
                edges.append(edge(e['type'], e['source'], p['id']))
    categories = set()
    boundaries = set()

    def observe(label, jid, year, metric, family, value, source_id, locator, **extra):
        cid = category(family, year) if family else None
        if cid and cid not in categories:
            categories.add(cid)
            nodes.append(node('CrimeCategory', cid, canonicalName=family + ' official registered cases',
                              family=family, definition='NCRB principal-offence-rule registered FIR cases; not victims',
                              classificationSystem='IPC/BNS and SLL transition' if year == 2024 else 'IPC and SLL',
                              classificationVersion='NCRB-CII-2024-table-definitions',
                              comparabilityStatus='not-directly-comparable-across-2024' if year == 2024 else 'comparable-with-qualification',
                              aggregationPolicy='Sum mutually exclusive jurisdictions only; categories overlap; never add women/cyber to total'))
        boundary = identity('boundary', jid, 'official-reporting-2022-2024')
        if boundary not in boundaries:
            boundaries.add(boundary)
            nodes.append(node('BoundaryVersion', boundary, jurisdictionId=jid, boundaryContext='official-state-ut-reporting-2022-2024',
                              verificationStatus='publication-row-verified-exact-effective-dates-unresolved',
                              description='NCRB State/UT geography, not metropolitan Delhi; no inferred Census boundary equivalence'))
            edges.append(edge('HAS_BOUNDARY_VERSION', jid, boundary))
        logical = identity('metric', jid, year, metric, cid or 'population')
        identifier = identity('observation', logical, revision)
        s = sources[source_id]
        props = dict(logicalKey=logical, jurisdictionId=jid, referenceYear=year, metricType=metric,
                     unit={'registered_cases': 'registered-cases', 'published_crime_rate': 'cases-per-100000-persons', 'chargesheet_rate': 'percent', 'population': 'persons'}[metric],
                     availability='available' if value is not None else 'unavailable',
                     observationMethod='projected' if metric == 'population' else 'reported',
                     sourceAuthority='government-source', validationStatus='source-verified', revisionId=revision,
                     sourceArtifacts=['sha256:' + s['sha256']], sourceLocator=json.dumps(locator, sort_keys=True),
                     transformation='Source numeric cell preserved; lakh population multiplied by 100000 only where explicitly identified',
                     boundaryId=boundary, qualityFlags=['IPC_BNS_TRANSITION_NOT_DIRECTLY_COMPARABLE'] if year == 2024 else [], **extra)
        if value is None:
            props['unavailableReason'] = 'Source missing marker; never zero-filled'
        else:
            props['value'] = value
        if cid:
            props['categoryId'] = cid
        nodes.append(node(label, identifier, **props))
        edges.extend([edge('HAS_POPULATION_OBSERVATION' if label == 'PopulationObservation' else 'HAS_CRIME_OBSERVATION', jid, identifier),
                      edge('DERIVED_FROM', identifier, revision), edge('APPLIES_TO_BOUNDARY', identifier, boundary)])
        if cid:
            edges.append(edge('CLASSIFIED_AS', identifier, cid))

    for family, table in data.items():
        if family == 'national':
            continue
        for row in table['rows']:
            values = row['values']; jid = row['jurisdictionId']
            for col, year in enumerate((2022, 2023, 2024)):
                value_col = 4 if family == 'ipc-bns' and year == 2024 else col
                observe('CrimeObservation', jid, year, 'registered_cases', family, values[value_col], family,
                        {**row['locator'], 'column': str(year) + (' Total IPC+BNS' if family == 'ipc-bns' and year == 2024 else '')})
            offset = 5 if family == 'ipc-bns' else 3
            population, rate, chargesheet = values[offset:offset + 3]
            for metric, value, column in [('published_crime_rate', rate, offset + 2), ('chargesheet_rate', chargesheet, offset + 3)]:
                extra = {'denominatorDefinition': 'female population' if family == 'women' else 'total population'} if metric == 'published_crime_rate' else {'denominatorDefinition': 'cases chargesheeted / cases disposed of by police during year; not registration cohort'}
                if family == 'women':
                    extra.update(denominatorOriginalValue=population, denominatorOriginalUnit='lakh females', denominatorReferenceYear=2024)
                observe('CrimeObservation', jid, 2024, metric, family, value, family, {**row['locator'], 'column': column}, **extra)
            if family == 'total':
                observe('PopulationObservation', jid, 2024, 'population', None, int(round(population * 100000)), family,
                        {**row['locator'], 'column': '2024 projected population lakh'}, originalValue=population, originalUnit='lakh',
                        projectionMethod='Technical Group on Population Projections July 2020, National Commission on Population, MoHFW')
            if family == 'ipc-bns':
                for idx, component in ((2, 'ipc-component'), (3, 'bns-component')):
                    observe('CrimeObservation', jid, 2024, 'registered_cases', component, values[idx], family,
                            {**row['locator'], 'column': component}, comparabilityStatus='partial-year-statutory-classification-not-full-year-equivalence')
    logical = sorted(n['properties']['logicalKey'] for n in nodes if n['label'].endswith('Observation') and n['properties']['revisionId'] == revision)
    nodes.append(node('DatasetRevision', revision, datasetSha256=manifest['contentSha256'], sourceContentSha256=manifest['contentSha256'],
                      transformationVersion=VERSION, revisionStatus='reconciled', correctionDescription='Explicit expanded official snapshot; preserves retained 2020-2022 values and adds independently sourced categories and periods', logicalKeys=logical))
    edges.append(edge('SUPERSEDES', revision, old_revision))
    marker = node('GraphSchema', MODERN_SCHEMA, activeRevisionId=revision, migrationVersion=VERSION, status='complete', publicationSequence=1,
                  compatibilityLogicalKeys=next(n['properties']['compatibilityLogicalKeys'] for n in nodes if n['label'] == 'GraphSchema'),
                  retainedSchemaId='ci:temporal-schema')
    nodes.append(marker)
    edges.append(edge('HAS_ACCEPTED_REVISION', MODERN_SCHEMA, revision))
    plan['nodes'] = sorted(nodes, key=lambda n: n['properties']['id'])
    plan['relationships'] = sorted(edges, key=lambda e: e['id'])
    plan['modernRevisionId'] = revision
    plan['planSha256'] = content_hash({k: v for k, v in plan.items() if k != 'planSha256'})
    return validate_plan(plan)
