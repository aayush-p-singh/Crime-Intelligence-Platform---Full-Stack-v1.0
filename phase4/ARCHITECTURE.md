# Temporal statistical graph, version 1

Decision: retain the 36 flat `State` nodes as an immutable compatibility and recovery baseline. Add an owned statistical/provenance graph alongside them. Application retrieval switches explicitly between the legacy projection and a validated temporal snapshot; it never silently substitutes one for the other.

The graph contains aggregate statistical evidence only. Relationships express membership, classification, geography, extraction and provenance. They do not describe causation, individual criminality, suspects or criminal networks.

```mermaid
graph LR
  G[GraphSchema] -->|HAS_ACCEPTED_REVISION| R[DatasetRevision]
  R -->|BELONGS_TO_RELEASE| S[SourceRelease]
  R -->|SUPERSEDES when evidenced| P[Prior DatasetRevision]
  J[Jurisdiction] -->|HAS_BOUNDARY_VERSION| B[BoundaryVersion]
  J -->|HAS_CRIME_OBSERVATION| C[CrimeObservation]
  J -->|HAS_POPULATION_OBSERVATION| O[PopulationObservation]
  C -->|CLASSIFIED_AS| K[CrimeCategory]
  C -->|APPLIES_TO_BOUNDARY| B
  O -->|APPLIES_TO_BOUNDARY when resolved| B
  C -->|DERIVED_FROM| R
  O -->|DERIVED_FROM| R
  L[Legacy State: preserved properties, no new edges]
```

## Identity and dictionary

The [frozen jurisdiction registry](jurisdictions.json) assigns internal `ci:j:NNNN` identifiers. These are not official geographic codes and are not regenerated when names change. The initial mapping uses the validated 28-state/eight-UT registry, with explicitly evidenced aliases. A renamed jurisdiction retains its internal ID after a reviewed registry revision. Official codes remain absent until verified.

Other identities are deterministic SHA256-based internal IDs. Source release identity includes artifact path and protected content hash. The retained DatasetRevision identity includes the recovered source-content identity and transformation version. A logical metric slot identifies jurisdiction, reporting year, metric type and category. An observation identifies that slot within an immutable dataset revision. Boundary identity is explicit on the observation and through an edge; alternative boundary interpretations must be separate revisions/observations, never duplicate accepted values in one slot. Synthetic fixture IDs are deterministic test identifiers and cannot enter primary migration.

| Label | Meaning / important properties | Current evidence |
|---|---|---|
| `Jurisdiction` | Stable internal ID, canonical name, type, IN country identifier, aliases, identity status and retained quality flags | 36 curated identities; no invented official administrative codes |
| `BoundaryVersion` | Jurisdiction, geography context, description, verification status, source artifact | 36 retained reporting contexts and 34 qualified Census contexts; exact effective dates unresolved |
| `CrimeCategory` | Stable ID, definition, classification system/version and aggregation policy | IPC+SLL aggregate and overlapping crimes-against-women aggregate only |
| `CrimeObservation` | Logical slot, jurisdiction, category, year, metric, value/unit, availability, method, authority, validation, revision, source locator and quality flags | Three annual aggregate counts; 2022 published crime/chargesheet rates; women-crime count and derived share |
| `PopulationObservation` | Jurisdiction/year/boundary, persons, original value/unit, normalization, method, source and quality metadata | 36 projected 2022 values; 34 retained Census 2011 counts and two explicit unavailable records |
| `SourceRelease` | Retained artifact identity/path/checksum and provenance classification | Four statistical source artifacts; no fabricated URLs, publisher metadata, publication/retrieval dates |
| `DatasetRevision` | Immutable extraction snapshot, dataset/source hashes, transformation, correction description, logical-slot coverage manifest and actual creation timestamp | One reconciled historical snapshot initially; additional/conflicting revisions tested in isolation |
| `GraphSchema` | Schema/migration version, active revision pointer, publication sequence, required compatibility-slot manifest and actual publication timestamp | One atomic accepted-snapshot selection |

Every new node has both `TemporalEntity` and its specific label, plus `owner=crime-intel-phase4-v1`. Legacy `State` nodes gain neither new labels nor properties nor edges. No legacy crime field is removed. The retained ML model and notebook are protected assets, not graph observations of validated future risk.

The machine-readable [schema manifest](artifacts/schema-manifest.json) lists required fields, types, units, DDL, enforcement boundaries and generated counts. The [evidence manifest](artifacts/evidence-manifest.json) lists actual categories, boundary qualifications, source releases and revision metadata. [temporal-plan.json](artifacts/temporal-plan.json) includes every planned node, edge and observation locator.

## Relationship dictionary and cardinalities

| Relationship | Direction and rule |
|---|---|
| `HAS_BOUNDARY_VERSION` | Jurisdiction -> BoundaryVersion; exactly one owning jurisdiction per boundary, zero or more versions per jurisdiction |
| `HAS_CRIME_OBSERVATION` | Jurisdiction -> CrimeObservation; exactly one jurisdiction parent per observation |
| `HAS_POPULATION_OBSERVATION` | Jurisdiction -> PopulationObservation; exactly one jurisdiction parent per observation |
| `CLASSIFIED_AS` | CrimeObservation -> CrimeCategory; exactly one category; no invented parent-category hierarchy |
| `APPLIES_TO_BOUNDARY` | Observation -> BoundaryVersion; exactly one when boundaryId exists, absent for the two unavailable 2011 populations; jurisdiction must match |
| `DERIVED_FROM` | Observation -> DatasetRevision; exactly one immutable extraction revision |
| `BELONGS_TO_RELEASE` | DatasetRevision -> SourceRelease; at least one retained input; current revision uses four artifacts |
| `HAS_ACCEPTED_REVISION` | GraphSchema -> DatasetRevision; exactly one accepted coherent snapshot; pointer and edge must agree |
| `SUPERSEDES` | New DatasetRevision -> prior revision; only an explicit correction/publication workflow may add it; no predecessor is invented for the initial revision |

Relationship IDs derive from type and both endpoints. Neo4j uniqueness enforces edge ID uniqueness; application validation additionally detects duplicate semantic edges, incorrect direction, orphans and wrong cardinality. No relationship is created between jurisdictions because their counts happen to resemble each other.

## Time and revisions

Reference year is the reporting period. A boundary context is a geographic interpretation, not a verified effective-date claim. Publication and retrieval dates are unknown for current retained artifacts and remain absent. `ingestedAt`, `revisionCreatedAt` and `publishedAt` record actual graph operations; none is substituted for a source date. Current query time is not evidence freshness.

The selected approach is a coherent, explicitly accepted snapshot rather than a full bitemporal system. Default queries traverse the current accepted revision. Explicit revision queries reproduce earlier values, including a superseded or provisional candidate. Prior observation values and source releases remain immutable. A revision has an exact logical-slot coverage manifest; publication must include all required compatibility slots. Missing data slots remain explicit availability records.

Conflicting source values are retained in separate provisional revisions. They are not averaged, merged or automatically promoted. Only an explicitly selected, complete reconciled revision can become current, atomically updating the marker and its selection edge. The previous selection is still reproducible through its revision ID and retained evidence. A publication sequence orders local acceptances; this is not a source publication date. Tests retain a provisional disagreement, publish a complete synthetic correction and confirm old snapshots still return their original values.

The Phase 4 primary writer is deliberately restricted to the exact protected-source reconstruction. General conflict/revision publication is exercised only through test-only plan injection on `temporal-test`. Phase 5/6 ingestion must establish source authenticity and correction approval before extending primary publication. Structural reconciliation alone never grants official-source certification.

## Statistical definitions and missingness

Source authority, observation method and validation status are independent dimensions. Current source authority is retained derived evidence; methods distinguish reported counts/rates, derived shares, Census joins and projections. Validation is repository-reconciled, not independently source-certified.

Counts are integer registered cases, not victims. Crime-rate units are cases per 100,000 persons; chargesheet rates and women-crime shares are percentages with distinct denominator definitions. Women-crime counts overlap IPC+SLL totals and must not be added to them. Derived women-crime share is validated against same-revision numerator/denominator. Population2022 retains original lakh values and an explicit integer persons conversion. It is a projection with unverified methodology, not a Census observation or live estimate.

Missing Telangana/Ladakh Census populations have no `value` and no invented Census boundary. Andhra Pradesh/Jammu & Kashmir have explicit incompatible historical geography qualifications. The merged D&N Haveli/Daman & Diu identity retains the existing source reconciliation; no exact merger date/equivalence is invented. Compatible rates require matching year and boundary IDs; mixed Census-2011/crime-2022 rates remain unavailable as analytical rates. The old mixed-year number is preserved only as the same clearly qualified legacy diagnostic in compatibility output.

## Community Edition enforcement

The installed **Neo4j Community 5.26.34** executes 13 new uniqueness constraints and two period indexes. IDs are unique across TemporalEntity; jurisdiction names are unique; `(logicalKey,revisionId)` is unique separately for crime and population observations; IDs are unique for each allowed relationship type. Existing State.name uniqueness remains.

Property existence/type/key constraints are Enterprise features, so required fields, integer/finite types, units, cardinalities, lineage, accepted coverage, ownership and State immutability are enforced by input validation, atomic post-write verification and integrity tests. [Neo4j 5 constraint documentation](https://neo4j.com/docs/cypher-manual/5/constraints/) supports this edition distinction. Actual `SHOW CONSTRAINTS`/`SHOW INDEXES` verification checks definitions and ONLINE status, not just command success.

DDL is a separate transaction boundary and may remain after a failed data migration. All data nodes, relationships and the accepted marker are written in one bounded transaction. Driver retries are bounded. Failed writes roll back; an unpublished known partial import can resume only if every existing owned entity exactly matches the intended plan. Unexpected/conflicting content is never deleted or overwritten automatically. A damaged already-published snapshot fails closed and requires investigation/recovery.

## Reader and frontend integration

`CIP_READER_MODE` selects `legacy` or `temporal`. `X-Crime-Intel-Reader` and readiness identify the mode. No temporal read falls back silently. Both modes feed the same AnalyticsService, preserving current API paths, values, units, ordering, auth, CIO/model and PDF definitions. Fixed `crime2020`/`crime2021`/`crime2022` fields are compatibility response fields only; the temporal schema stores years as data.

Year-independent read services provide observations, periods, category filters, population, comparisons, trends, compatible rates, revisions, boundaries, source lineage and graph neighborhoods. Every query structure is fixed/allowlisted, values are parameters, ordering is deterministic and results are bounded. New public `/api/temporal/*` endpoints expose historical aggregate evidence; protected Phase 3 policies are unchanged. Invalid filters fail explicitly. Source/revision details can be inspected on actual graph nodes.

The graph page uses its existing canvas/framework/layout and a bounded persisted neighborhood (maximum 80 nodes, 200 relationships). It includes actual IDs, label types, reporting years, source checksums and real edge types. Existing cyan/slate colors are reused to distinguish entity types; this is functional taxonomy support, not a redesign. Legacy mode explicitly labels its State-only projection and reports that temporal relationships exist in the database.

## Future ingestion and population contract

Phase 5/6 inputs must include: source artifact bytes/checksum, verified or explicitly unresolved publisher/title/URL/date provenance; immutable source-release and revision identities; transformation version and correction description; reviewed stable jurisdiction/category IDs and boundary context; reference period; metric type/unit; numeric value or explicit unavailable reason; original population value/unit; source row/field/cells; independent authority/method/validation dimensions; quality flags and accepted-snapshot coverage manifest. Unknown publication dates/URLs remain unavailable.

Validation must reconcile counts against source tables, check units/types/missingness/geography, reject duplicate logical slots, distinguish overlapping categories, compare conflicting revisions and explicitly determine publication eligibility. Partial/provisional data cannot silently replace the accepted compatibility snapshot. Additional reporting years use observation data, not new State properties or DDL. IPC/SLL/BNS categories require independently defined classification/version IDs and explicit comparability rules; similar names alone do not make them equivalent.

Phase 7 may introduce evidenced `ProjectionModel` entities and `PROJECTED_USING` links from population observations when methodology/version/input provenance are verified. No such placeholder node/model is instantiated now, and no clock/estimation engine is implemented. These integrations extend the evidence model without changing its time, source or revision principles.

The preserved Phase 13 owner requirements remain deferred: premium minimal identity-preserving design, muted colors, Antigravity-inspired motion, polished responsive interactions/KPIs/charts/transitions/loading, dark/light modes, performance and reduced-motion accessibility. Purple, pink, neon and flat/absolute gray are excluded from that future redesign. No Phase 13 modernization is performed here.
