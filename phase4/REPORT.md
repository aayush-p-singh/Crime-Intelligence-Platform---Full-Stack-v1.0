# Crime-Intel 2.0: Phase 4 implementation report

Verified locally on 8 December 2026, Asia/Kolkata. Operational instructions are in [README.md](README.md); the architecture decision, dictionaries, temporal semantics and future ingestion contract are in [ARCHITECTURE.md](ARCHITECTURE.md). Sanitized executed evidence is in [evidence](evidence). Raw logs, credentials, native archives, extracted packages and screenshots remain ignored.

## 1. Executive Summary

The recovered primary now contains a genuine temporal statistical/provenance graph alongside its unchanged 36 State nodes. An atomic, additive migration creates 438 managed entities and 1,297 evidenced relationships. Current application statistics reconcile exactly with the accepted historical baseline, and the normal application runs in explicit temporal mode. A fresh native backup was independently restored and verified; logical reconstruction, rollback, revision conflicts and additional-year support were exercised in isolation.

## 2. Phase 4 Status

**COMPLETE for the authorized local historical migration.** Primary migration, application compatibility, source lineage, graph display, backups/restoration and applicable acceptance criteria were runtime-verified. Live OAuth and paid-provider success remain inherited unverified integrations, not claims made by this phase. Model outputs remain experimental. No newer real crime dataset, scheduled synchronization, live population engine, public deployment, remote push or Phase 5 work occurred.

## 3. Phase 3 Git Checkpoint

Scoped local checkpoint: **`1225e3eff85f58cbe74ed1f54f14adc0e3d2ba35`**, `feat(application): restore historical analytics and enforce evidence integrity`, on the new branch **`recovery/crime-intel-v2-phase4`**. Parent is Phase 2 checkpoint `9e8699b5e6e153f5e284e1be66c43605fcc4db2c`.

Before committing, the full Phase 3 report/contracts/rollback guidance and actual changes were checked; all six hashes, both original archive hashes and primary integrity were reverified. All 122 backend, nine frontend and 14 browser baseline checks passed; build, TypeScript and lint passed with 29 warnings. Public response fixtures and repeated timings were recorded. Sixty-six explicitly listed Phase 3 files were screened against actual configured credentials and staged; no unrelated owner work was found. No indiscriminate add, reset, force-push or remote operation was used. [Checkpoint evidence](evidence/checkpoint-preflight.json).

Phase 4 changes remain reviewable working-tree changes. Earlier reports describe their own historical handoffs; their older branch/uncommitted statements are not the current Git status.

## 4. Original Asset Preservation

The two original CSVs, processed CSV, Census workbook, notebook and original Random Forest artifact remain byte-identical. Final verification reads their actual SHA256 values, not timestamps. The original `.env` files and tracked historical `.venv` were not modified. The guarded destructive importer remains guarded and was not executed for migration. [Full hashes and final verification](evidence/final-preservation-reconciliation.json).

## 5. Original Backup Preservation

Original Phase 2 native SHA256 remains **`bd416cec438e133505cc783ef2c7fa8823111f586fc8a7686e37f5c0201640b0`**; original logical SHA256 remains **`4dbdfc1d9d8316d255b3b285a9a9bff5dda1a3a2dc3a10b98f153cd3d5322cc0`**. Neither archive was overwritten. Fresh Phase 4 pre/post dumps and logical packages use separate timestamped destinations and manifests.

## 6. Selected Graph Architecture

New owned entities use `TemporalEntity` plus one specific label: Jurisdiction, BoundaryVersion, CrimeCategory, CrimeObservation, PopulationObservation, SourceRelease, DatasetRevision or GraphSchema. State nodes remain the immutable compatibility/recovery layer, with no new labels, properties or edges.

The model stores reference years as observation data, not permanent year-specific jurisdiction properties. A current accepted snapshot supplies the application; explicit revision queries retain reproducible earlier evidence. Observations carry original source locators, units, availability and independent authority/method/validation dimensions.

## 7. Architecture Decision Rationale

A coherent accepted-snapshot approach is proportionate to the current small dataset and simpler than a full bitemporal framework. It avoids silent per-metric mixing of disagreeing sources. Publication requires complete compatibility-slot coverage; provisional conflicts stay separate. Prior revisions/values are retained rather than overwritten. The accepted pointer and relationships change atomically with observations.

Stable frozen internal jurisdiction IDs avoid mutable names as the sole identity. Category definitions explicitly prevent adding overlapping women-crime counts to total IPC+SLL cases. Unresolved geography/dates remain unresolved. Current primary writes accept only exact reconstruction from the protected inputs; generalized revision publication is demonstrated exclusively in the isolated test role. [Decision and limitations](ARCHITECTURE.md).

## 8. Mermaid Graph Schema

```mermaid
graph LR
  G[GraphSchema] -->|HAS_ACCEPTED_REVISION| R[DatasetRevision]
  R -->|BELONGS_TO_RELEASE| S[SourceRelease]
  R -->|SUPERSEDES when evidenced| P[Prior revision]
  J[Jurisdiction] -->|HAS_BOUNDARY_VERSION| B[BoundaryVersion]
  J -->|HAS_CRIME_OBSERVATION| C[CrimeObservation]
  J -->|HAS_POPULATION_OBSERVATION| O[PopulationObservation]
  C -->|CLASSIFIED_AS| K[CrimeCategory]
  C -->|APPLIES_TO_BOUNDARY| B
  O -->|APPLIES_TO_BOUNDARY when available| B
  C -->|DERIVED_FROM| R
  O -->|DERIVED_FROM| R
  L[Legacy State: preserved, separate projection]
```

These are statistical classification/geography/provenance relationships. They do not establish real-world causation or criminal networks.

## 9. Implemented Node Labels

| Specific label | Primary count | Meaning |
|---|---:|---|
| State | 36 | Original preserved compatibility baseline |
| Jurisdiction | 36 | Stable internal identity, 28 states/eight UTs |
| BoundaryVersion | 70 | 36 retained reporting contexts and 34 Census contexts |
| CrimeCategory | 2 | IPC+SLL aggregate and overlapping women-crime aggregate |
| CrimeObservation | 252 | 108 annual counts and 144 other supported 2022 metric records |
| PopulationObservation | 72 | 36 projected 2022 values, 34 Census values and two unavailable records |
| SourceRelease | 4 | Retained statistical artifact identities/checksums |
| DatasetRevision | 1 | Initial reconciled extraction snapshot |
| GraphSchema | 1 | Accepted revision and compatibility coverage selection |

Total is **474 nodes**. `TemporalEntity` is an additional ownership label on the 438 new nodes and must not be counted again as separate entities. No placeholder ProjectionModel is instantiated.

## 10. Implemented Relationship Types

| Relationship | Primary count |
|---|---:|
| HAS_BOUNDARY_VERSION | 70 |
| HAS_CRIME_OBSERVATION | 252 |
| HAS_POPULATION_OBSERVATION | 72 |
| CLASSIFIED_AS | 252 |
| APPLIES_TO_BOUNDARY | 322 |
| DERIVED_FROM | 324 |
| BELONGS_TO_RELEASE | 4 |
| HAS_ACCEPTED_REVISION | 1 |
| SUPERSEDES | 0 initially; tested with isolated revisions |

Total is **1,297 relationships**. Names, direction, cardinalities and evidence requirements are defined in ARCHITECTURE and the schema manifest. No predecessor, causal edge, cross-jurisdiction similarity edge or individual/suspect connection was invented.

## 11. Schema Constraints and Indexes

The actual Neo4j Community 5.26.34 instance executed and verified **13 new uniqueness constraints and two period indexes**, in addition to the retained State.name uniqueness. Constraints cover global TemporalEntity IDs, jurisdiction names, observation logical-key/revision pairs and relationship IDs for allowed types. Period indexes cover jurisdiction, reference year and revision for both observation labels. Definitions and ONLINE status are checked, not merely names.

Existence/type/key constraints are Enterprise features, so required fields, numeric/list types, units, direction, cardinality, source linkage, accepted coverage and legacy preservation are enforced in validation and integrity tests. [Schema manifest](artifacts/schema-manifest.json), [Neo4j 5 edition documentation](https://neo4j.com/docs/cypher-manual/5/constraints/).

## 12. Temporal Observation Semantics

Reporting year, boundary context, source publication/retrieval dates, ingestion time, revision creation, local acceptance time and current query time are distinct. Current publication/retrieval dates and exact boundary dates remain absent with explicit unknown/unresolved statuses. Actual operation timestamps require a timezone.

Logical metric identity, source observation within a revision and dataset revision identity are distinct. Default queries select one accepted revision; explicit revision IDs reproduce prior values. Snapshot coverage prevents duplicate/missing accepted slots. Compatibility output retains 2020/2021/2022 fields for existing clients, while generic observation/period/trend/comparison services are year-independent. Fixed compatibility fields are not new temporal database properties.

## 13. Jurisdiction and Boundary Handling

[jurisdictions.json](jurisdictions.json) freezes internal IDs independently of mutable display names and retains evidenced aliases. No official administrative code is invented. Reporting contexts are not claims about independently verified exact effective dates.

Telangana/Ladakh Census 2011 values remain unavailable with no numeric value or invented 2011 boundary. Andhra Pradesh/Jammu & Kashmir retain incompatible Census-versus-reporting geography qualifications. The merged UT retains source reconciliation without fabricated merger dates/equivalence. Compatible derived rates require matching reference year and boundary; mixed-year Census normalization is not promoted as valid analytics. [Boundary register](artifacts/evidence-manifest.json).

## 14. Source Provenance Model

Every observation links to its extraction revision and retained source releases. Its sourceArtifacts/sourceLocator identify relevant original CSV rows/fields or Census cells, and transformation text explains extraction, reconciliation or normalization. Source checksums remain the protected hashes. No current artifact is automatically classified as independently source-verified government publication.

Source authority, observation method and validation status remain separate. Reported counts/rates, derived shares, Census joins and projections are distinguishable. Original projected population in lakh is retained beside integer normalized persons. Official download URLs/publication dates are unavailable and never fabricated. [Evidence manifest](artifacts/evidence-manifest.json) and the full plan preserve locators/flags.

## 15. Dataset Revision Model

The initial snapshot has one reconciled DatasetRevision and four retained input releases. Its coverage manifest lists 324 logical observation/availability slots. GraphSchema selects one complete accepted revision. Superseded or provisional revisions remain queryable explicitly; default analytics do not silently merge disagreements.

Tests persist a provisional conflicting value without changing the accepted value, explicitly publish a complete synthetic correction, retain all three revisions and reproduce the earlier value. The primary Phase 4 writer cannot accept this test override. A complete accepted snapshot can cost additional storage per revision; no delta/bitemporal framework was introduced without scale evidence.

## 16. Migration Rehearsal Results

A fresh pre-migration native primary dump was restored into separately enrolled staging and temporal-test homes on separate loopback ports. Staging dry-run wrote nothing; atomic migration and repeat verified exact content, constraints, counts and legacy preservation. Invalid plans, conflicts, duplicate relationships, orphans, wrong direction/types, timestamp corruption and unintended targets were rejected in isolation.

Injected transaction failure rolled back all data and the accepted marker. A known matching unpublished partial import resumed safely. Verified owned staging data was rolled back without deleting State nodes, reconstructed from the logical package and reapplied idempotently. A revision coverage manifest was added during development rehearsal before primary migration; the earlier exact owned staging plan was removed only after full verification. [Rehearsal gate](evidence/rehearsal.json), [atomic rollback](evidence/atomic-rollback.json), [logical reconstruction](evidence/logical-reconstruction.json).

## 17. Primary Migration Results

Primary apply was gated on passing rehearsal/tests, current staging verification and the verified fresh pre-backup. A primary dry-run preceded apply. Migration completed in **9.2645 seconds** on this machine, including schema/data work, and committed one complete accepted graph. Repeat migration reported **writes=false, idempotent=true**. All original State properties and types remained unchanged. [Execution](evidence/migration-primary.json), [repeat](evidence/migration-primary-repeat.json).

## 18. Actual Node and Relationship Counts

Final read-only verification confirms **474 total nodes and 1,297 total relationships**, including **438 managed new nodes**. Label/type counts are in sections 9/10 and [primary integrity](evidence/primary-integrity.json). Counts were calculated from validated inputs and then checked against the actual graph, not invented as migration targets. Final primary contains no synthetic fixture and no post-2022 CrimeObservation.

## 19. Historical Statistical Reconciliation

| Metric | Verified result |
|---|---:|
| Registered crimes 2020 | 6,601,285 |
| Registered crimes 2021 | 6,096,310 |
| Registered crimes 2022 | 5,824,946 |
| Combined 2020-2022 | 18,522,541 |
| Reported crimes against women 2022 | 445,256 |
| Jurisdiction coverage | 36/36 |
| Retained projected 2022 population, persons | 1,379,740,000 |
| Derived 2022 rate per 100,000 projected persons | 422.17707684056415, displayed 422.18 |

Women-crime counts overlap the aggregate and are not added again. Rates/percentages are not unweighted national averages. Missing values remain unavailable, and population units/ref years are preserved. These are repository-reconciled historical values, not independent official-source certification or actual unreported crime incidence. [Final reconciliation](evidence/final-preservation-reconciliation.json).

## 20. Idempotency and Transaction Verification

Staging, temporal-test, primary and packaged-plan reapplication prove repeat idempotency with no duplicate entities/edges. Uniqueness constraints reject duplicate IDs; validation rejects duplicate logical slots/semantic relationships and foreign content. One bounded data transaction covers nodes, edges and accepted selection. DDL is separate and may remain after a failed data transaction; no partial accepted graph is exposed. [Tests](evidence/backend-tests.json), [transaction evidence](evidence/atomic-rollback.json).

## 21. Additional-Year Extensibility Test

An explicitly synthetic **2023** Delhi count **321,000** was written only to temporal-test, using existing labels/category/jurisdiction and no `crime2023` property. A synthetic publication date in **2099** demonstrates that publication year is not reporting year. Explicit synthetic correction **320,300** replaces accepted 2022 value only after complete test publication; original **320,274** remains reproducible via its earlier revision ID. YoY retrieval works across 2022/2023 without changing schema.

All synthetic records were removed through verified owned cleanup, and the canonical test graph was reconstructed. Primary checks confirm zero post-2022 crime observations and zero synthetic classifications/flags. No real newer dataset was acquired. [Extensibility evidence](evidence/revision-extensibility.json).

## 22. Backward Compatibility Results

Both readers feed the same AnalyticsService formulas. Representative public response fixtures compare exactly against Phase 3 for metrics, map data, state detail, ordered comparisons, all report scopes, experimental prediction and executive summary, excluding intentional graph expansion and generation timestamps. Existing paths, types, nulls, units, order and auth remain.

The mode is explicit in `X-Crime-Intel-Reader` and readiness; temporal errors never silently fall back. Explicit legacy rollback remains usable even when temporal evidence is damaged: temporal readiness/metrics 503, selected legacy readiness 200 and correct **5,824,946**. [Rollback evidence](evidence/reader-rollback.json), [browser switching](evidence/reader-switch-browser.json).

## 23. Graph Visualization Integration

The existing graph canvas/framework/page now displays actual Jurisdiction, observation, boundary, category, source and revision entities and actual persisted edge types. The Delhi neighborhood contains **19 nodes and 40 relationships**; it is bounded to at most 80 nodes/200 links. Its count is scoped to the returned neighborhood, distinct from global primary counts.

Source/category search buttons provide accessible inspection of actual properties/checksums, and existing zoom/fit controls work. Lazy canvas attachment now receives the existing force-spacing configuration. Existing colors, navigation, layout and animation framework are preserved. Dense label polishing remains future UI work; no new visual theme was introduced. Graph links explicitly do not imply causation or criminal networks.

## 24. CIO, ML and PDF Regression Results

CIO consumes temporal historical values through the shared analytical layer and identifies the accepted revision in evidence. National/state/year/follow-up behavior, unsupported-current disclosures and bounded isolated conversations remain functional. Providers are mocked/disabled; no live AI success is asserted.

Original SHA256-verified sklearn 1.9.0 inference still returns Andhra Pradesh High, Delhi High and Nagaland Low with real classifier probabilities and explicit experimental limitations. No model retraining, risk from connectivity, future count or individual criminality claim was added.

All three actual browser PDF downloads reconcile with API summaries, annual totals and every state row. National has nine pages, Delhi two and comparison three. All **14 pages** were rendered with Poppler and visually reviewed; no clipping/overlap was observed. Existing Symbol/ArialUnicode fallback notices did not prevent legible Latin text. Period/source/population/availability/model caveats remain. [PDF checks](evidence/pdf-tests.json).

## 25. Authentication Regression Results

All preserved auth tests pass: trusted verification, invalid/expired/tampered/malformed claims/signatures, authorization boundaries, missing configuration, resource limits and no injected development bypass. Temporal CIO rejects unauthorized calls and succeeds with isolated signed test identities. Browser reader switching retains protected access. No service-role credentials or private history enter graph/API public evidence. Actual Google OAuth/network provider success remains unverified and unchanged from Phase 3.

## 26. Backend, Frontend and Browser Test Results

Final combined backend result: **162 passed in 186.22 seconds, zero failed/skipped**, comprising the preserved 122 tests and 40 Phase 4 cases. Original flat tests keep the original test role; temporal tests use a distinct enrolled target. Runner blocks external sockets and dotenv/provider settings. [Backend results](evidence/backend-tests.json).

Frontend: **nine Node tests passed**. Before checkpoint, the unchanged 14-browser baseline passed. Temporal validation: **15 browser checks passed, zero runtime errors**, plus a separate real temporal database outage/recovery test, explicit legacy/back-to-temporal browser switches and normal primary-startup/graph/source inspection. The final lazy-ref repair was verified in the normal primary browser, TypeScript and production build. [Browser checks](evidence/browser-tests.json), [outage](evidence/browser-database-outage.json), [normal startup](evidence/local-startup.json).

An intermediate fixture comparison used Windows default decoding rather than UTF-8; specifying the fixture encoding fixed it without changing expected values. An intermediate browser route callback outlived its test; awaiting the fulfilled response and the exact unavailable KPI fixed synchronization rather than ignoring the error. Final checks pass; no test was weakened to invent success.

## 27. Production Build and Lint Results

Production build, TypeScript and scoped formatting checks pass. Full ESLint passes with **0 errors and 29 warnings**, unchanged from the accepted baseline. Existing explicit-any/refresh warnings and build/framework advisories remain visible; no unrelated lint cleanup, theme/dependency/animation replacement or public deployment occurred. [Frontend check summary](evidence/frontend-checks.json).

## 28. Performance Measurements

Repeated local medians, milliseconds (10 samples per operation):

| Operation | Pre-migration legacy | Post legacy projection | Post temporal |
|---|---:|---:|---:|
| National historical aggregation | 15.17 | 9.37 | 118.43 |
| Single jurisdiction | 12.80 | 8.53 | 80.34 |
| Comparison | 13.90 | 8.39 | 74.13 |
| Source lineage | Unavailable | 6.49 | 3.36 |
| Graph neighborhood/projection | 23.90 | 894.95 | 150.80 |

Temporal reads perform extra evidence/coverage traversals. Legacy graph projection now verifies preserved source-backed State integrity before describing an expanded database; it is not the same graph operation as the original one-node view. `EXPLAIN` demonstrates an actual **NodeIndexSeek** for jurisdiction/year/revision lookup. Migration took 9.2645 seconds. Summed primary data-file sizes were **2,201,597 bytes before** and **5,046,467 bytes after**; this is not OS allocated space or JVM memory.

These are small, machine-specific local measurements, taken alongside validation work, not controlled production-scale benchmarks or scalability guarantees. Full samples/plans are in [before](evidence/performance-before.json) and [after](evidence/performance-after.json).

## 29. Backup and Restoration Results

Fresh pre-migration native SHA256: **`394c7423180eb8ac624ee542f6939aa7b45a399e3a615f26f7cde2e9424e8085`**. Post-migration native SHA256: **`d9182063882b93577f49b70e147b47f24c22cc3c386a90cd9d7f4e15587d0616`**, **270,632 bytes**. Versioned manifests retain Neo4j/schema/migration identity, hashes, graph counts and numerical targets. The independent temporal-restore instance matches primary field by field, including schema, owned entities/edges and legacy properties. [Pre](evidence/pre-migration-backup.json), [post](evidence/post-migration-backup.json), [restoration](evidence/native-restoration.json).

The logical package includes protected inputs, recovery/temporal tools, schema/evidence plan and reviewed application integration files relative to the Phase 3 checkpoint. Per-member checksums and isolated extraction are verified. Packaged code rebuilds the same canonical plan from packaged originals, and that packaged plan reconstructs staging idempotently after scoped rollback. Final archive SHA/size are in [logical backup](evidence/logical-backup.json); [logical reconstruction](evidence/logical-reconstruction.json) records the actual database proof. Original Phase 2 archives remain independent and unchanged.

## 30. Files Created

`phase4` contains the schema/plan/migration/verification/reader/query/operations modules, role-specific test server, regression runners/tests, browser/switch/outage/PDF tooling, manifest/benchmark/logical-backup utilities, frozen identity registry, architecture/operations/report docs and generated sanitized artifacts/evidence. Exact created paths are in [files.json](evidence/files.json). Machine-local binaries, stores, configs, archives, screenshots and sessions are excluded.

## 31. Files Modified

Nine existing paths: Flask app, ApplicationConfig, Neo4j connection allowlist, AnalyticsService, CIO evidence metadata, existing knowledge-graph route, Phase 3 startup script and the two recovery role/target allowlists. Existing recovery logic/constraints remain for the original three roles; three dedicated Phase 4 roles extend it. Historical Phase 2 manifests remain historical evidence, not silently rewritten descriptions of new tools. Existing original source files, model, notebook, environment files, legacy environment and remaining UI are untouched. [Exact inventory](evidence/files.json).

## 32. Commands Executed

Commands included protected/source/archive SHA checks; `phase3.run_tests` and unchanged browser/Node/build/TS/lint baseline; explicitly scoped Git add/commit/branch; clean stop/native dump/restart; fresh isolated native restores; `phase4 generate`, target-aware dry-run, atomic apply/repeat and verify; `phase4.run_tests`; logical package/extracted standalone rebuild and staged reconstruction; primary apply/repeat; native post-backup and restore; benchmark/EXPLAIN; browser/PDF/reader-switch/outage scripts; final primary verification and normal Phase 3 startup. Reproducible commands and target precautions are in README. No remote push or paid AI command was used.

## 33. Security and Isolation Verification

Explicit enrolled loopback targets, database IDs/edition/version, role/home/port checks and primary rehearsal gates protect migration. Value parameters are never concatenated into Cypher; dynamic DDL labels/types are fixed allowlisted schema constants. Application reads are allowlisted and read-only. Invalid input is rejected before mutation; conflicting owned/unrelated data is not replaced automatically.

Targeted cleanup is limited to exact verified Phase 4-owned IDs on staging/temporal-test; primary cleanup is prohibited by that helper. Primary rollback uses explicit readers or isolated backups. Tests cannot inject new revisions/synthetic values into primary. All six source hashes and both original archive hashes still match; final primary has no synthetic/post-2022 crime observations. Credential scanning and file inventory are in [security-scan.json](evidence/security-scan.json). No secrets were committed or remotely sent.

## 34. Remaining Blockers

No essential Phase 4 blocker remains. Optional live OAuth/AI/voice success remains unverified and disabled/mock-verified as inherited. Original official source URLs/publication metadata, exact geographic effective dates/equivalence and projection methodology remain unresolved; they are represented honestly rather than fabricated. The model is technically compatible, not scientifically validated.

## 35. Deferred Technical Debt

Official source certification/new releases and IPC/BNS comparability belong to Phase 5. Scheduled/revision-aware ingestion and pagination for substantially larger histories belong to Phase 6. ProjectionModel/methodology and population clocks remain Phase 7. Temporal model evaluation/retraining remains Phase 8. Advanced CIO retrieval and persistent/distributed conversations remain Phase 9. Live incident feeds remain Phase 10. Production configuration, monitoring, distributed limits/security and automated operations remain Phase 11; research/commercial evaluation remains Phase 12.

Current compatibility reports deliberately retain 2020-2022; generic temporal APIs handle reporting years as data. Current source/metric registry and primary publication are intentionally approved-baseline-only, not an autonomous ingestion product. Full-snapshot revisions trade storage for clarity/reproducibility. Future finer-grained periods, boundary equivalence, conflict adjudication and larger bounded-query pagination require evidenced inputs and reviewed extensions. Graph label density and report pagination polish remain UI debt, not fabricated-data fallbacks.

Phase 13 owner design requirements remain recorded in ARCHITECTURE: premium minimal identity-preserving experience; muted colors; Antigravity-inspired motion, polished KPI/chart/route/hover/press/loading interactions; dark/light modes; performance and reduced motion. Purple, pink, neon and flat/absolute gray are excluded from that future redesign. No such redesign was implemented now.

## 36. Acceptance Criteria Checklist

| Area | Executed result |
|---|---|
| Preservation/checkpoint | Six protected hashes and both original archives unchanged; scoped local Phase 3 checkpoint; State properties/labels/degrees preserved |
| Architecture | Versioned deterministic entities, real relationships, separate time/provenance/geography/revision/missingness dimensions |
| Schema | Actual Community DDL, uniqueness/index verification, application-enforced types/cardinalities/lineage |
| Migration | Fresh staging restore, non-mutating dry-run, real atomic primary apply, repeat idempotency, conflict/rollback/interruption tests |
| Historical integrity | 36 jurisdictions, all annual/women totals, population units, unavailable Census/boundary decisions retained |
| Application | Exact representative historical contracts, auth/CIO/model/PDF regressions, genuine graph inspection, explicit reader rollback/switching |
| Extensibility | Isolated synthetic year/revisions, no fixed-year schema change or synthetic primary data |
| Recovery | Fresh pre/post native backups, independent post-restore verification, logical standalone/staged reconstruction |
| Quality | 162 backend, nine frontend, baseline/temporal browser, real outage, TS/build/format/lint; warnings unchanged |
| Boundaries | Local zero-expenditure work; no model retrain, new real year, scheduler, live feed, deployment, remote push or Phase 5 work |

## 37. Rollback Instructions

Stop only the owned app backend, restart the same startup mechanism with `-ReaderMode legacy`, and check readiness/header plus historical totals. Explicit legacy selection uses the verified State baseline even if temporal evidence is damaged; temporal failures never silently trigger it. Switching back requires a complete validated temporal graph. This path was tested with real corrupted test evidence and in browser mode switches.

For storage recovery, preserve the working copy, verify the chosen pre/post archive and restore into a separately enrolled fresh destination; verify all expected contents before any reviewed target switch. Do not overwrite the only working copy. Logical recovery reconstructs Phase 2 States from protected inputs, then the canonical temporal plan. Existing occupied staging/restore homes must not be overwritten.

For code rollback, preserve later owner work and review the diff against `1225e3e`; archive/save a patch and restore only explicitly selected paths if requested. Do not hard-reset, clean, blanket-delete or force-push. Pair a full return to old Phase 3 code with a verified flat restore; its historical exact-flat verifier intentionally rejects an expanded graph. Primary graph deletion is unnecessary and not provided as a rollback shortcut.

## 38. Future Ingestion Contract Summary

Phase 5/6 must supply immutable source bytes/hash and honest publication/retrieval/publisher/URL authority; reviewed jurisdiction/category/boundary IDs; reporting period, metric/unit, finite values or availability reason; original population units; exact row/field/cell locators; transformation/revision identity and correction predecessor; independent authority/method/validation status; quality flags; complete acceptance coverage and explicit conflict/publication approval. A matching checksum or category name alone does not establish official authenticity/comparability.

Additional-year observations reuse the schema. Distinct IPC/SLL/BNS definitions require versioned category identities. Population projection integration must identify a verified methodology/model, not relabel a projection as Census or live population. Full contract and limitations are in ARCHITECTURE; no scheduled sync was implemented.

## 39. Recommended Exact Scope of Phase 5

After separate owner approval: discover and verify official NCRB releases, publisher URLs/dates/files/table definitions and checksums; determine the latest actually available reporting periods; reconcile jurisdiction/boundary coverage and IPC/BNS category comparability; build a reviewed extraction into the documented ingestion contract; stage/reconcile accepted revisions and preserve historical snapshots before any approved primary publication. Explicitly distinguish registered cases, victims, rates, population denominators and revisions.

Do not silently include autonomous scheduling, population clocks, model retraining, advanced CIO/RAG, live incident feeds, public deployment or UI redesign. Those remain separately authorized later phases. **Implementation stops at the Phase 4 boundary.**
