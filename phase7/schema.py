"""Phase 7 additive demographic graph schema on Neo4j Community 5.26."""
OWNER_P7 = "crime-intel-phase7-v1"
SCHEMA_VERSION_P7 = 1
MIGRATION_VERSION_P7 = "demographic-v1"
DEMOGRAPHIC_SCHEMA_ID = "ci:demographic-schema"
DEMOGRAPHIC_COUNTRY_ID = "ci:country:IN"

LABELS_P7 = (
    "Jurisdiction",
    "BoundaryVersion",
    "ProjectionModel",
    "PopulationObservation",
    "SourceRelease",
    "DatasetRevision",
    "GraphSchema",
)

RELATIONSHIPS_P7 = {
    "HAS_BOUNDARY_VERSION": ("Jurisdiction", "BoundaryVersion"),
    "HAS_POPULATION_OBSERVATION": ("Jurisdiction", "PopulationObservation"),
    "APPLIES_TO_BOUNDARY": ("PopulationObservation", "BoundaryVersion"),
    "PROJECTED_USING": ("PopulationObservation", "ProjectionModel"),
    "DERIVED_FROM": (("PopulationObservation", "ProjectionModel"), "DatasetRevision"),
    "BELONGS_TO_RELEASE": ("DatasetRevision", "SourceRelease"),
    "HAS_ACCEPTED_REVISION": ("GraphSchema", "DatasetRevision"),
    "SUPERSEDES": ("DatasetRevision", "DatasetRevision"),
}

REQUIRED_P7 = {
    "Jurisdiction": ("canonicalName", "jurisdictionType", "countryId", "aliases", "identityStatus", "qualityFlags"),
    "BoundaryVersion": ("jurisdictionId", "boundaryContext", "verificationStatus", "description", "coverageQualification"),
    "ProjectionModel": (
        "modelName",
        "seriesId",
        "sourceSeries",
        "sourceEdition",
        "projectionVariant",
        "methodology",
        "interpolationMethod",
        "validFrom",
        "validUntil",
        "uncertaintyDisclosure",
        "revisionId",
    ),
    "PopulationObservation": (
        "logicalKey",
        "jurisdictionId",
        "referenceYear",
        "referenceDate",
        "seriesId",
        "projectionVariant",
        "modelId",
        "metricType",
        "unit",
        "availability",
        "observationMethod",
        "sourceAuthority",
        "validationStatus",
        "revisionId",
        "sourceArtifacts",
        "sourceLocator",
        "transformation",
        "coverageQualification",
        "qualityFlags",
    ),
    "SourceRelease": (
        "artifact",
        "contentSha256",
        "sourceAuthority",
        "provenanceStatus",
        "publicationDateStatus",
        "retrievalDateStatus",
        "title",
        "publisher",
        "edition",
        "url",
    ),
    "DatasetRevision": (
        "datasetSha256",
        "sourceContentSha256",
        "transformationVersion",
        "revisionStatus",
        "correctionDescription",
        "logicalKeys",
    ),
    "GraphSchema": (
        "activeRevisionId",
        "migrationVersion",
        "status",
        "publicationSequence",
        "compatibilityLogicalKeys",
    ),
}

DDL_P7 = [
    "CREATE CONSTRAINT ci7_rel_projected_using IF NOT EXISTS FOR ()-[r:PROJECTED_USING]-() REQUIRE r.id IS UNIQUE",
    "CREATE INDEX ci7_population_series_date IF NOT EXISTS FOR (n:PopulationObservation) ON (n.owner, n.revisionId, n.jurisdictionId, n.seriesId, n.referenceDate)",
    "CREATE INDEX ci7_population_cursor IF NOT EXISTS FOR (n:PopulationObservation) ON (n.owner, n.revisionId, n.id)",
]
DDL_P7_NAMES = [stmt.split()[2] for stmt in DDL_P7]
