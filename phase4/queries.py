"""Fixed read-only query structures; request values are parameters, never Cypher text."""
ACTIVE = 'MATCH (s:GraphSchema {id:$schemaId,owner:$owner,status:"complete"})-[:HAS_ACCEPTED_REVISION]->(r:DatasetRevision) RETURN properties(s) AS schema, properties(r) AS revision'
JURISDICTIONS = 'MATCH (j:Jurisdiction {owner:$owner}) RETURN properties(j) AS jurisdiction ORDER BY j.canonicalName LIMIT $limit'
CATEGORIES = 'MATCH (c:CrimeCategory {owner:$owner}) RETURN properties(c) AS category ORDER BY c.id LIMIT $limit'
CRIME = '''MATCH (j:Jurisdiction {owner:$owner})-[:HAS_CRIME_OBSERVATION]->(o:CrimeObservation {revisionId:$revisionId})-[:DERIVED_FROM]->(r:DatasetRevision {id:$revisionId})
MATCH (o)-[:CLASSIFIED_AS]->(c:CrimeCategory) WHERE c.id=o.categoryId
AND ($jurisdictionId IS NULL OR j.id=$jurisdictionId) AND ($year IS NULL OR o.referenceYear=$year) AND ($category IS NULL OR o.categoryId=$category) AND ($metric IS NULL OR o.metricType=$metric)
AND EXISTS { MATCH (o)-[:APPLIES_TO_BOUNDARY]->(b:BoundaryVersion) WHERE b.id=o.boundaryId AND b.jurisdictionId=j.id }
AND all(artifact IN o.sourceArtifacts WHERE EXISTS { MATCH (r)-[:BELONGS_TO_RELEASE]->(s:SourceRelease) WHERE s.artifact=artifact })
RETURN properties(o) AS observation ORDER BY o.referenceYear,o.jurisdictionId,o.categoryId,o.metricType LIMIT $limit'''
POPULATION = '''MATCH (j:Jurisdiction {owner:$owner})-[:HAS_POPULATION_OBSERVATION]->(o:PopulationObservation {revisionId:$revisionId})-[:DERIVED_FROM]->(r:DatasetRevision {id:$revisionId})
WHERE ($jurisdictionId IS NULL OR j.id=$jurisdictionId) AND ($year IS NULL OR o.referenceYear=$year)
AND (o.availability='unavailable' OR EXISTS { MATCH (o)-[:APPLIES_TO_BOUNDARY]->(b:BoundaryVersion) WHERE b.id=o.boundaryId AND b.jurisdictionId=j.id })
AND all(artifact IN o.sourceArtifacts WHERE EXISTS { MATCH (r)-[:BELONGS_TO_RELEASE]->(s:SourceRelease) WHERE s.artifact=artifact })
RETURN properties(o) AS observation ORDER BY o.referenceYear,o.jurisdictionId LIMIT $limit'''
REVISIONS = 'MATCH (r:DatasetRevision {owner:$owner}) RETURN properties(r) AS revision ORDER BY r.revisionCreatedAt,r.id LIMIT $limit'
LINEAGE = '''MATCH (o:TemporalEntity {id:$id,owner:$owner})-[:DERIVED_FROM]->(r:DatasetRevision)-[:BELONGS_TO_RELEASE]->(s:SourceRelease)
WHERE (o:CrimeObservation OR o:PopulationObservation) AND s.artifact IN o.sourceArtifacts
RETURN properties(o) AS observation, properties(r) AS revision, properties(s) AS source ORDER BY s.artifact LIMIT $limit'''
BOUNDARIES = 'MATCH (j:Jurisdiction {id:$jurisdictionId,owner:$owner})-[:HAS_BOUNDARY_VERSION]->(b:BoundaryVersion) RETURN properties(b) AS boundary ORDER BY b.id LIMIT $limit'
GRAPH_NODES = 'MATCH (n:TemporalEntity {owner:$owner}) WHERE n.id IN $ids RETURN labels(n) AS labels,properties(n) AS node ORDER BY n.id LIMIT $limit'
GRAPH_EDGES = 'MATCH (a:TemporalEntity {owner:$owner})-[r]->(b:TemporalEntity {owner:$owner}) WHERE a.id IN $ids AND b.id IN $ids AND r.owner=$owner RETURN a.id AS source,b.id AS target,type(r) AS type,r.id AS id ORDER BY r.id LIMIT $limit'
GRAPH_SOURCES = 'MATCH (r:DatasetRevision {id:$revisionId,owner:$owner})-[:BELONGS_TO_RELEASE]->(s:SourceRelease) RETURN s.id AS id ORDER BY s.id LIMIT $limit'
READ_QUERIES=frozenset((ACTIVE,JURISDICTIONS,CATEGORIES,CRIME,POPULATION,REVISIONS,LINEAGE,BOUNDARIES,GRAPH_NODES,GRAPH_EDGES,GRAPH_SOURCES))
