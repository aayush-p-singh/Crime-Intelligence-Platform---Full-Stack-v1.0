"""Small explicit schema for aggregate statistical evidence on Neo4j 5.26 Community."""
OWNER = "crime-intel-phase4-v1"
SCHEMA_VERSION = 1
MIGRATION_VERSION = "historical-temporal-1"
SCHEMA_ID = "ci:temporal-schema"
LABELS = ("Jurisdiction", "BoundaryVersion", "CrimeCategory", "CrimeObservation", "PopulationObservation", "SourceRelease", "DatasetRevision", "GraphSchema")
RELATIONSHIPS = {
    "HAS_BOUNDARY_VERSION": ("Jurisdiction", "BoundaryVersion"),
    "HAS_CRIME_OBSERVATION": ("Jurisdiction", "CrimeObservation"),
    "HAS_POPULATION_OBSERVATION": ("Jurisdiction", "PopulationObservation"),
    "CLASSIFIED_AS": ("CrimeObservation", "CrimeCategory"),
    "APPLIES_TO_BOUNDARY": (("CrimeObservation", "PopulationObservation"), "BoundaryVersion"),
    "DERIVED_FROM": (("CrimeObservation", "PopulationObservation"), "DatasetRevision"),
    "BELONGS_TO_RELEASE": ("DatasetRevision", "SourceRelease"),
    "HAS_ACCEPTED_REVISION": ("GraphSchema", "DatasetRevision"),
    "SUPERSEDES": ("DatasetRevision", "DatasetRevision"),
}
METRIC_UNITS = {
    "registered_cases": "registered-cases", "published_crime_rate": "cases-per-100000-persons",
    "chargesheet_rate": "percent", "share_registered_cases": "percent",
    "population": "persons",
}
REQUIRED = {
    "Jurisdiction": ("canonicalName", "jurisdictionType", "countryId", "aliases", "identityStatus", "qualityFlags"),
    "BoundaryVersion": ("jurisdictionId", "boundaryContext", "verificationStatus", "description"),
    "CrimeCategory": ("canonicalName", "definition", "classificationSystem", "classificationVersion", "aggregationPolicy"),
    "SourceRelease": ("artifact", "contentSha256", "sourceAuthority", "provenanceStatus", "publicationDateStatus", "retrievalDateStatus"),
    "DatasetRevision": ("datasetSha256", "sourceContentSha256", "transformationVersion", "revisionStatus", "correctionDescription", "logicalKeys"),
    "GraphSchema": ("activeRevisionId", "migrationVersion", "status", "publicationSequence", "compatibilityLogicalKeys"),
}
OBSERVATION_REQUIRED = ("logicalKey", "jurisdictionId", "referenceYear", "metricType", "unit", "availability", "observationMethod", "sourceAuthority", "validationStatus", "revisionId", "sourceArtifacts", "sourceLocator", "transformation", "qualityFlags")

# Labels/types below come only from this trusted allowlist, never request input.
DDL = ["CREATE CONSTRAINT ci4_entity_id IF NOT EXISTS FOR (n:TemporalEntity) REQUIRE n.id IS UNIQUE",
       "CREATE CONSTRAINT ci4_jurisdiction_name IF NOT EXISTS FOR (n:Jurisdiction) REQUIRE n.canonicalName IS UNIQUE"]
DDL += [f"CREATE CONSTRAINT ci4_{label.lower()}_logical_revision IF NOT EXISTS FOR (n:{label}) REQUIRE (n.logicalKey, n.revisionId) IS UNIQUE" for label in ("CrimeObservation", "PopulationObservation")]
DDL += [f"CREATE CONSTRAINT ci4_rel_{name.lower()} IF NOT EXISTS FOR ()-[r:{name}]-() REQUIRE r.id IS UNIQUE" for name in RELATIONSHIPS]
DDL += [f"CREATE INDEX ci4_{label.lower()}_period IF NOT EXISTS FOR (n:{label}) ON (n.jurisdictionId, n.referenceYear, n.revisionId)" for label in ("CrimeObservation", "PopulationObservation")]
DDL_NAMES = [statement.split()[2] for statement in DDL]
