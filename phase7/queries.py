"""Fixed read-only Cypher queries for Phase 7 demographic retrieval."""

DEMOGRAPHIC_ACTIVE = (
    'MATCH (s:GraphSchema {id:$schemaId,owner:$owner,status:"complete"})-[:HAS_ACCEPTED_REVISION]->(r:DatasetRevision) '
    "RETURN properties(s) AS schema, properties(r) AS revision"
)

DEMOGRAPHIC_MODELS = (
    "MATCH (m:ProjectionModel {owner:$owner})-[:DERIVED_FROM]->(r:DatasetRevision {id:$revisionId}) "
    "RETURN properties(m) AS model ORDER BY m.id LIMIT $limit"
)

DEMOGRAPHIC_SOURCES = (
    "MATCH (r:DatasetRevision {id:$revisionId,owner:$owner})-[:BELONGS_TO_RELEASE]->(s:SourceRelease) "
    "RETURN properties(s) AS source ORDER BY s.id LIMIT $limit"
)

DEMOGRAPHIC_BOUNDARIES = (
    "MATCH (b:BoundaryVersion {owner:$owner}) "
    "RETURN properties(b) AS boundary ORDER BY b.id LIMIT $limit"
)

DEMOGRAPHIC_OBSERVATIONS_PAGE = (
    "MATCH (o:PopulationObservation {owner:$owner,revisionId:$revisionId}) "
    "WHERE o.id>$after "
    "AND ($jurisdictionId IS NULL OR o.jurisdictionId=$jurisdictionId) "
    "AND ($seriesId IS NULL OR o.seriesId=$seriesId) "
    "RETURN properties(o) AS observation ORDER BY o.id LIMIT $limit"
)

DEMOGRAPHIC_OBSERVATIONS_COUNT = (
    "MATCH (o:PopulationObservation {owner:$owner,revisionId:$revisionId}) "
    "WHERE ($jurisdictionId IS NULL OR o.jurisdictionId=$jurisdictionId) "
    "AND ($seriesId IS NULL OR o.seriesId=$seriesId) "
    "RETURN count(o) AS count"
)

DEMOGRAPHIC_REVISIONS = (
    "MATCH (r:DatasetRevision {owner:$owner}) RETURN properties(r) AS revision ORDER BY r.revisionCreatedAt, r.id LIMIT $limit"
)

DEMOGRAPHIC_GRAPH_NODES = (
    "MATCH (n:TemporalEntity) WHERE n.id IN $ids AND n.owner IN $owners "
    "RETURN labels(n) AS labels, properties(n) AS node ORDER BY n.id LIMIT $limit"
)

DEMOGRAPHIC_GRAPH_EDGES = (
    "MATCH (a:TemporalEntity)-[r]->(b:TemporalEntity) "
    "WHERE a.id IN $ids AND b.id IN $ids AND r.owner IN $owners "
    "RETURN a.id AS source, b.id AS target, type(r) AS type, r.id AS id ORDER BY r.id LIMIT $limit"
)

DEMOGRAPHIC_READ_QUERIES = frozenset({
    DEMOGRAPHIC_ACTIVE,
    DEMOGRAPHIC_MODELS,
    DEMOGRAPHIC_SOURCES,
    DEMOGRAPHIC_BOUNDARIES,
    DEMOGRAPHIC_OBSERVATIONS_PAGE,
    DEMOGRAPHIC_OBSERVATIONS_COUNT,
    DEMOGRAPHIC_REVISIONS,
    DEMOGRAPHIC_GRAPH_NODES,
    DEMOGRAPHIC_GRAPH_EDGES,
})
