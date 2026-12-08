"""Reviewable schema/evidence dictionaries generated from the same migration inputs."""
from recovery.assets import ROOT,write_json
from phase4.plan import build_plan,counts
from phase4.schema import *


def generate():
    plan=build_plan()
    labels={label:{'required':['id','owner','schemaVersion',*(OBSERVATION_REQUIRED if label.endswith('Observation') else REQUIRED[label])],'propertyTypes':{'id':'string; deterministic internal identity','owner':'string; fixed migration ownership','schemaVersion':'integer',**({'referenceYear':'integer reporting year','value':'integer for counts/persons; finite float for rates; absent when unavailable','sourceArtifacts':'list of retained artifact paths','sourceLocator':'JSON string with original row/field/cells','qualityFlags':'list of strings'} if label.endswith('Observation') else {})}} for label in LABELS}
    schema={'schemaVersion':SCHEMA_VERSION,'migrationVersion':MIGRATION_VERSION,'owner':OWNER,'labels':labels,'relationships':{k:{'sourceLabels':list(a) if isinstance(a,tuple) else [a],'targetLabel':b} for k,(a,b) in RELATIONSHIPS.items()},'constraintsAndIndexes':DDL,'databaseEnforced':['TemporalEntity.id uniqueness','Jurisdiction.canonicalName uniqueness','CrimeObservation/PopulationObservation (logicalKey,revisionId) uniqueness','Relationship id uniqueness for each allowed type'],'applicationEnforced':['Required fields and numeric/list types','Metric units and availability','Cardinality and direction','Source/revision linkage','Accepted snapshot coverage','Legacy State immutability','No foreign managed graph contents'],'metricUnits':METRIC_UNITS,'runtimeTimestamps':{'ingestedAt':'Actual graph insertion time, not crime year/publication date','revisionCreatedAt':'Actual revision materialization timestamp','publishedAt':'Actual active-snapshot selection timestamp'},'unknownMetadata':'Publication/retrieval dates, official URLs/codes and exact boundary effective dates are absent; statuses explicitly say unknown/unresolved','reservedNotInstantiated':['ProjectionModel; Phase 7 supplies an evidenced methodology and relationship to population observations'],'expectedCounts':counts(plan),'planSha256':plan['planSha256'],'editionVerification':'Actual Neo4j Community 5.26.34 executed all DDL; existence/type/key constraints are application-enforced; see https://neo4j.com/docs/cypher-manual/5/constraints/'}
    write_json(ROOT/'phase4/artifacts/schema-manifest.json',schema)
    write_json(ROOT/'phase4/artifacts/evidence-manifest.json',{'planSha256':plan['planSha256'],'categories':[n['properties'] for n in plan['nodes'] if n['label']=='CrimeCategory'],'boundaryRegister':[n['properties'] for n in plan['nodes'] if n['label']=='BoundaryVersion'],'sourceReleases':[n['properties'] for n in plan['nodes'] if n['label']=='SourceRelease'],'datasetRevisions':[n['properties'] for n in plan['nodes'] if n['label']=='DatasetRevision']})
    return {'schemaManifest':'phase4/artifacts/schema-manifest.json','evidenceManifest':'phase4/artifacts/evidence-manifest.json'}


if __name__=='__main__':print(generate())
