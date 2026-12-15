# Crime-Intel 2.0: Phase 5 implementation report

Verified locally on 15 December 2026, Asia/Kolkata. This report records executed results. Government originals, full normalized table reproductions, credentials, database homes, logs, screenshots and recovery archives remain owner-local and ignored. Operational commands are in [README.md](README.md).

## 1. Executive Summary

Crime-Intel now publishes independently acquired NCRB **2023 and 2024** observations alongside its preserved 2020-2022 baseline. The actual latest reporting year displayed is **2024**. Primary contains **1,863 nodes and 6,564 persisted relationships**, with every original State node/property and original temporal revision preserved. Latest/explicit-year analytics, provenance, classification qualifications, CIO retrieval and all three PDF exports work locally.

| Capability | Phase 4 | Phase 5 |
|---|---|---|
| Crime reporting years | 2020-2022 | 2020-2024; latest 2024 |
| Category definitions | 2 retained aggregates | 14 versioned definitions |
| Provenance | 4 retained artifacts; official URLs unresolved | 11 releases; 7 verified government downloads; 1,008 official observations with page/row/column lineage |
| Dataset revisions | 1 | 2; previous observations and marker retained |
| Graph | 474 nodes / 1,297 edges | 1,863 nodes / 6,564 edges |
| Backend tests | 162 | 208 distinct passing tests |
| Frontend tests | 9 | 9 passing tests |
| Browser validation | 15 accepted checks | Baseline 15 rerun; 22 expanded checks; actual outage and normal primary startup |
| Selection | Explicit legacy/temporal historical projection | Latest/explicit years, metric coverage, source/freshness metadata; explicit legacy remains |

No Phase 5 commit/push, paid AI call, public deployment or Phase 6 scheduler was performed.

## 2. Phase 5 Status

**COMPLETE for the authorized local 2023-2024 modernization scope.** Official bytes were acquired, parsed and reconciled; isolated candidate/publication checks passed; primary publication and idempotency were executed; native restoration and logical reconstruction succeeded; application, browser and PDF behavior were verified.

This does not classify optional unacquired datasets, unresolved publication dates, automatic correction promotion or live services as complete. Official observations, retained history, derived rates, missing values, isolated synthetic fixtures and experimental predictions remain distinct. Downloading alone never grants publication status.

## 3. Phase 4 Checkpoint Verification

Initial branch was `recovery/crime-intel-v2-phase4`, clean at `58105f6bde4553e6103bf513751752f6a2d24a62`; Phase 3 remains `1225e3e`. A dedicated local `recovery/crime-intel-v2-phase5` branch was created without modifying finalized Phase 4. A fresh read-only remote check confirmed Phase 4 at that hash and main at `42804a128e70de92db66e8ddbcce6430c9c17384`. HEAD still equals the accepted checkpoint; Phase 5 is uncommitted.

Actual database identity, Community 5.26.34 schema/constraints, 36 original State properties/types/degrees, and 474/1,297 baseline counts matched. The recorded primary PID no longer existed and both enrolled ports were unbound. Its stale runtime record was preserved and reconciled as stopped/unclean; the same instance restarted and exact integrity passed before a fresh clean backup. No store was deleted or replaced.

Free disk was **292,949,803,008 bytes**, about 272.8 GiB. Existing isolated Python 3.12.10, sklearn 1.9.0, Neo4j 5.26.34/JDK 21 and Node 24.14.0 were reused. Initial backend baseline: **162/162 in 212.70 seconds**; nine frontend and 15 browser baseline checks passed. [Files/environment](evidence/baseline-files.json), [graph](evidence/baseline-graph.json), [backend baseline](evidence/baseline-backend-tests.json), [browser baseline](evidence/baseline-browser-tests.json).

## 4. Protected Asset Preservation

The original IPC/SLL CSV, women-crime CSV, processed CSV, Census workbook, notebook and serialized Random Forest remain byte-identical. Their full original SHA256 values are rechecked in [baseline files](evidence/baseline-files.json) and [final verification](evidence/final-verification.json). Original env files and historical tracked virtual environment were not modified. Original State labels/properties/types/degrees remain exact. Neither original Phase 2 archive was overwritten; both original backup hashes match.

## 5. Latest Official Reporting Year Discovered

**2024** is the latest independently verified edition found as of 15 December 2026. The actual NCRB year selector lists 2024 as its highest option. An official [MHA/PIB answer dated 21 July 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287039&lang=1&reg=1) explicitly identifies CII 2024 as latest. Searches for 2023, 2024, 2025 and newer editions, plus an explicit public NCRB 2025 query, found no verified newer release. This is supported discovery, not proof that an unlisted release cannot exist.

Reporting year, source publication date, webpage update, metadata update, retrieval, ingestion and local acceptance are separate. Exact CII release date remains unknown; the PIB answer date and website footer are not substituted. [Discovery evidence](manifests/discovery.json).

## 6. Official Source Discovery Results

NCRB supplied the actual data. OGD/data.gov.in catalog context corroborated CII 2024 availability; its key-controlled resource API was not invoked. MHA/PIB supplied release and statutory context. Parliamentary answers and third-party mirrors were investigated as leads; third-party numbers were not statistical inputs.

Six official catalog/policy/context pages were retrieved, and seven NCRB PDFs acquired. Some default-language catalog filters returned no table rows while exact official PDFs remained accessible. No restriction was bypassed. [Registered sources](manifests/sources.json), [acquisition](manifests/acquisition.json), [discovery/access register](manifests/discovery.json).

## 7. Exact Verified Source URLs

- [CII 2024 Table 1.1, national reference](https://www.ncrb.mha.gov.in/uploads/files/TABLE119.pdf).
- [Table 1A.1, State/UT IPC/BNS](https://www.ncrb.mha.gov.in/uploads/files/TABLE1A12.pdf).
- [Table 1A.2, State/UT SLL](https://www.ncrb.mha.gov.in/uploads/files/TABLE1A22.pdf).
- [Table 1A.3, State/UT total](https://www.ncrb.mha.gov.in/uploads/files/TABLE1A32.pdf).
- [Table 3A.1, crimes against women](https://www.ncrb.mha.gov.in/uploads/files/TABLE3A12.pdf).
- [Table 9A.1, cybercrime](https://www.ncrb.mha.gov.in/uploads/files/TABLE9A12.pdf).
- [CII 2024 methodology](https://www.ncrb.mha.gov.in/uploads/files/7CIIMethodology2024.pdf).

Additional verified context: [NCRB catalog](https://www.ncrb.mha.gov.in/crime-in-india-table-content.html), [OGD publisher](https://data.gov.in/ministrydepartment/National%20Crime%20Records%20Bureau%20%28NCRB%29), [BNS commencement](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2036414&lang=2&reg=48), [copyright policy](https://www.ncrb.mha.gov.in/copyright-statement). Exact retrieval timestamps are in the acquisition manifest.

## 8. Acquired Datasets and Artifacts

| Source | Actual bytes | SHA256 |
|---|---:|---|
| National | 118,036 | `ab6a0b2202829501dfe446d34a5a389b21bf1feef1e44f84f2e97f5efb7ac48c` |
| IPC/BNS | 131,586 | `430d7677c69dab3ef965a007a464fbb5c95b2928462c737eb6f82d8758d65688` |
| SLL | 128,187 | `c318212bcc06ffe2556dd5ab7566078e537009051dd0ddfee8092a3e065ac071` |
| Total | 128,841 | `756b4d1a7906db95b9326db22942755d8063c33151f68c55213eb4b1a72ce518` |
| Women | 127,851 | `e6e7172febd7a10e66beb58edb659f43aa2b02b245c86385c5db037087ee3259` |
| Cyber | 128,198 | `43b7626dce02cf48fe80e9422290909c19b597eae5c06895de22f115997d54f1` |
| Methodology | 98,756 | `1afe0176ddd67ce146daf741f8294b4986528448c6c7099163120c88900877f7` |

Content type, signature and PDF parsing were checked. Immutable originals/full normalized reproductions stay owner-local while redistribution permission is unresolved. Raw text/cells, locators and normalized values are preserved; [normalized manifest](manifests/normalized.json) records hashes. CSV and merged-header Excel adapters were fixture-tested, not live official acquisitions. No OCR was necessary.

## 9. Inaccessible or Rejected Sources

The investigated MHA URL `https://www.mha.gov.in/MHA1/Par2017/pdfs/par2025-pdfs/RS03122025/407.pdf` returned 404 and was not ingested. The `www.ncrb.gov.in` web-reader entry was inaccessible through that reader; official `www.ncrb.mha.gov.in` documents worked directly. Mirrors, source summaries and unsupported equivalence claims were not official numerical inputs. No newer-year values were fabricated.

No manual download is needed for essential acquired tables. For a future blocked file, use its exact registered publisher page through ordinary permitted access, retain original bytes and run the same identity/hash validation. Do not bypass CAPTCHA/authentication or accept an HTML error page as data. [Access/rejection register](manifests/discovery.json).

## 10. Reporting Years Integrated

Official 2023/2024 observations are ingested and published. The newer publication's 2022 cells are retained under separate official category identities; compatibility keeps the original 2022 provenance. Original 2020/2021 counts and 2022 observations/revision survive unchanged.

| Year | Total registered cases | Women cases | Cybercrime cases | Core coverage |
|---|---:|---:|---:|---:|
| 2020 | 6,601,285 | unavailable | unavailable | 36/36 |
| 2021 | 6,096,310 | unavailable | unavailable | 36/36 |
| 2022 | 5,824,946 | 445,256 | 65,893, official parallel category | 36/36 |
| 2023 | 6,241,569 | 448,211 | 86,420 | 36/36 |
| 2024 | 5,885,867 | 441,534 | 101,928 | 36/36 |

Unavailable earlier women/cyber values are not zero. All 72 overlapping State total/women comparisons match the retained 2022 values exactly.

## 11. Crime Categories Integrated

Total, IPC (2022/2023), combined IPC/BNS (2024), SLL, women and cybercrime were integrated, with separate 2024 IPC/BNS component counts. Five official summary tables provide 2022-2024 counts and 2024 State rates/chargesheet percentages. Twelve additional versioned identities plus two originals are **not** 14 mutually exclusive totals. Women/cyber overlap general aggregates.

Children, economic/property/violent offences, senior-citizen, SC/ST and trafficking catalogs were investigated but not extracted/validated. Detailed court disposal/conviction cohorts and city/district expansion remain unimplemented, not invented.

## 12. Geographic Coverage

All 28 states/eight UTs map to frozen Phase 4 internal IDs. A&N aliases and the wrapped merged-UT row are explicit; no row is dropped or doubled. Delhi is the full UT, not the metropolitan city. AP/Telangana and J&K/Ladakh remain separate. Thirty-six publication-reporting boundary contexts are added; exact effective dates and Census equivalence are unresolved. No official identifier or overlapping city-to-State aggregation was manufactured.

## 13. Extraction Methodology

`acquisition.py` enforces government-host HTTPS, validated redirects, bounded timeouts/two attempts, streaming limits, signatures and immutable SHA-addressed storage. Duplicate checks retain first-retrieval metadata; previous manifest/source/normalized versions survive.

`extraction.py` checks table identity, single-page layout, expected numeric width, 36 unique serial/jurisdiction rows, national rows, integral/nonnegative counts, finite rates and missing markers. The one known wrapped UT label is explicitly assembled. All eight source pages were rendered and inspected. Full count columns reconcile to national rows and State IPC/BNS+SLL partitions; Table 1.1 independently corroborates national totals. Downloaded scripts, macros and untrusted executables were never executed.

## 14. Data Normalization

Raw cells/text and page/row/column locators remain alongside normalized values. Thousands separators are removed only for parsing; true zero remains zero, missing markers remain unavailable and counts/persons remain integral. Lakh converts explicitly to persons. Jurisdiction, boundary, category, metric, period, release and revision identities are distinct. No fixed-year State properties were added.

Planning freshly re-extracts source bytes, checks all seven artifact hashes/signatures, matches acquisition metadata to reviewed registration, and compares normalized content hashes. Plan/verification construction is filesystem-read-only. [Normalization identity](manifests/normalized.json).

## 15. IPC/BNS Classification Handling

[Official MHA evidence](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2036414&lang=2&reg=48) establishes commencement on 1 July 2024 except BNS section 106(2). Commencement does not establish statistical equivalence. The actual 2024 table contains separate IPC/BNS columns.

IPC **1,903,047** plus BNS **1,641,561** equals **3,544,608**; SLL **2,341,259** yields total **5,885,867**. Components are not treated as equivalent full-year series. Pre-transition and 2024 IDs carry comparability status; unqualified cross-2024 YoY/continuous chart joins are suppressed. Women-table original IPC+SLL wording is preserved and legal equivalence qualified. No offence-level conversion was invented. [Classification dictionary](manifests/dictionaries.json).

## 16. Statistical Definitions

Counts are principal-offence-rule FIR registrations, not victims, accused persons or all actual incidence. Published and derived rates remain distinct. Chargesheet percentages use police-disposed cases, not newly registered cases, as denominator. State percentages are not averaged nationally. Women/cyber categories overlap broader totals and cannot be added to them. Cross-period combined totals spanning incompatible statutory definitions are suppressed. [Metric dictionary](manifests/dictionaries.json).

## 17. Population Denominator Handling

The acquired State tables provide **2024** projected total population in lakh, normalized to persons with matching reporting boundary/year. Methodology names the Technical Group on Population Projections (July 2020), National Commission on Population, MoHFW. Women-rate observations retain separate female denominator values/unit/year; total population is not substituted. Historical NCRB methodology explicitly identifies female denominators for women rates.

2023 State denominators are unavailable in these tables, so derived rates requiring them remain unavailable. Table 1.1 national published reference rates/populations are preserved in the raw/normalized reference artifact rather than distributed to States. Original 2022 projections/Census 2011 retain their methods/qualifications. No live clock exists.

All **180** checked 2024 published State/category rates fall within intervals permitted by population rounded to 0.1 lakh and rates rounded to 0.1. Differences are recorded, never adjusted to force agreement. [Denominator validation](evidence/historical-and-denominator-validation.json).

## 18. National Reconciliation Results

All count columns in five tables match printed national rows. For every jurisdiction/year, total equals IPC/BNS plus SLL. Table 1.1 independently matches the total series **5,824,946; 6,241,569; 5,885,867**. Women totals are **445,256; 448,211; 441,534**; cybercrime **65,893; 86,420; 101,928**. No discrepancy was artificially distributed. [Executed reconciliation](evidence/reconciliation.json).

## 19. Jurisdiction Reconciliation Results

Each table has 36 unique State/UT records; subtotal rows are not extra jurisdictions. All 72 overlapping 2022 total/women counts match retained originals. Representative actual 2024 figures:

| Jurisdiction | Total cases | Women cases |
|---|---:|---:|
| Delhi | 297,666 | 13,396 |
| Bihar | 352,155 | 27,359 |
| A&N Islands | 1,697 | 156 |
| Merged D&N Haveli / Daman & Diu | 592 | 86 |

Delhi's original 2022 total remains 320,274. [Historical comparison](evidence/historical-and-denominator-validation.json).

## 20. Data Quality Findings

Published input has **zero unresolved critical numerical conflicts**. A source dash in a percentage remains unavailable; genuine zero cybercrime remains zero. Missing Census 2011 values and boundary qualifications survive.

The 2024 methodology first paragraph refers to 2023 while collection starts January 2025. This publication-internal inconsistency is recorded, not corrected or used to relabel years; table headings/period columns independently identify the statistical periods. Exact release dates, detailed legal equivalence and boundary effective dates remain unresolved. Registration practices/underreporting prevent causal, individual-risk or true-incidence claims. Selected official flags and inherited historical flags are scoped separately.

## 21. Source Provenance and Revision Handling

Original four releases/revision remain. Seven government releases add actual URLs, checksums, first retrieval timestamps and table identity. Every official observation has artifact/page/row/column lineage, linked through deterministic revision and source relationships. Operation timestamps are actual, not source dates.

Expanded revision: `ci:revision:abd53079e2a11bcf8ab5de48cdbf2f9f`. Plan SHA256: `a3007f2cfa6acaa954d99202eb7540f4070c33171140bf9f56aa1b7959a3e638`. It contains **1,332 observations: 1,008 official and 324 historical copies** retaining original methods/authority. Original 324 observations remain under their original revision; total stored observations are 1,656.

`revisions.py` separates changed statistical cells from artifact/layout changes. Previous artifact/manifest/normalized versions survive. Conflicting/unreviewed corrections fail closed; a changed checksum/title alone cannot replace accepted evidence. A future official successor needs explicit reviewed successor publication, rather than automatic promotion. Existing source evidence is not overwritten.

## 22. Ingestion Architecture

Modules separate discovery, acquisition, extraction, normalization, validation, reconciliation, diffing, deterministic planning, candidate import, publication, verification and recovery. Existing Phase 4 labels, constraints, units and provenance edges are reused.

A narrowly additive second GraphSchema marker selects official data while the original Phase 4 marker/revision remains exact. Default ingestion is a database-read-only dry-run; apply/publication are explicit. Exact enrollment, home/instance/database identity, protected inputs, source hashes and conflict state are verified before writes. Parameterized MERGEs use fixed label/type allowlists in bounded transactions; failures roll back. Unknown partial/foreign/conflicting content is rejected, never globally deleted.

## 23. Staging Ingestion Results

Owned isolated staging began at exact Phase 4. Dry-run, candidate import without official selection, explicit publication, full property/edge/schema/lineage verification and repeat idempotency were executed. Staging publication took **18.41 seconds** locally. Isolated tests proved candidate invisibility, failed-publication isolation, atomic failure, conflict rejection and selection rollback. [Dry run](evidence/staging-dry-run.json), [publication](evidence/staging-publication.json), [repeat](evidence/staging-repeat.json), [gate](evidence/rehearsal.json).

## 24. Primary Database Ingestion Results

Primary writes occurred only after passing rehearsal evidence tied to the exact plan, current staging verification and fresh pre-backup checksum verification. Candidate import took **15.97 seconds**, publication **10.46 seconds**. Repeat took **1.87 seconds**, returning `writes:false, idempotent:true`. Exact primary verification found unchanged legacy States and no synthetic entities. [Dry run](evidence/primary-dry-run.json), [candidate](evidence/primary-candidate.json), [publication](evidence/primary-publication.json), [repeat](evidence/primary-repeat.json), [integrity](evidence/primary-integrity.json).

## 25. Actual Node and Relationship Counts

| Label | Actual primary count |
|---|---:|
| State | 36 unchanged |
| Jurisdiction | 36 |
| BoundaryVersion | 106 |
| CrimeCategory | 14 |
| CrimeObservation | 1,476 |
| PopulationObservation | 180 |
| SourceRelease | 11 |
| DatasetRevision | 2 |
| GraphSchema | 2 |
| **Total** | **1,863** |

| Relationship | Actual primary count |
|---|---:|
| APPLIES_TO_BOUNDARY | 1,652 |
| BELONGS_TO_RELEASE | 15 |
| CLASSIFIED_AS | 1,476 |
| DERIVED_FROM | 1,656 |
| HAS_ACCEPTED_REVISION | 2 |
| HAS_BOUNDARY_VERSION | 106 |
| HAS_CRIME_OBSERVATION | 1,476 |
| HAS_POPULATION_OBSERVATION | 180 |
| SUPERSEDES | 1 |
| **Total** | **6,564** |

The original 474/1,297 graph is a retained subset. TemporalEntity is a second ownership label, not extra entities. Thirteen temporal uniqueness constraints/two period indexes plus original State.name uniqueness remain verified on Community Edition. Required types/cardinalities remain application-enforced where Community lacks Enterprise constraints.

## 26. Idempotency and Transaction Results

Staging/primary repeats made no writes. Real isolated failures before commit/during publication preserved prior selection and prevented candidate leakage. Altered inputs/targets/stored revision values were rejected; evidence survived rollback. Test cleanup removes only exact verified expansion IDs on temporal-test and rejects primary. Coverage, direction/cardinality, units, numeric types, timestamps and lineage are checked. [Focused results](evidence/focused-backend-tests.json), [primary repeat](evidence/primary-repeat.json).

## 27. Dynamic Year API Implementation

`/api/data/metadata` exposes actual available/latest core years, versioned categories, metric/category coverage, source URLs/authority/checksums, retrieval/ingestion/publication-date status and limitations. It exposes no private paths or credentials. Database health and annual freshness are distinct.

Existing analytical routes accept `?year=YYYY`; invalid/unavailable years fail explicitly. Default selection is maximum accepted core-total year, not an optional category or calendar year. Temporal routes retain category/metric/revision filters, lineage and original snapshot access. The fixed legacy snapshot disables year selection and rejects incompatible year filters rather than mislabelling 2022 values. Retrieval is bounded/ordered; legacy mode explicitly selects original history.

## 28. Dashboard and State Intelligence Integration

The shared year selector works on desktop/mobile in the existing visual language. Selection reloads cached requests so earlier values are not labelled newer. Home, dashboard, map, comparisons, rankings, briefing and report scopes use selected-year evidence. Source/freshness details qualify official additions, retained history and missing publication dates.

Historical charts include additional years with a classification gap; no unqualified continuity crosses 2024. Newer-year model classifications remain unavailable. Existing layout/framework/palette identity was preserved. The map's small retained diagnostic explicitly says 2020-2022, rather than implying a new-year trend. No premium redesign was attempted.

## 29. Knowledge Graph Integration

The existing canvas renders real persisted nodes/edges with year and versioned-category filtering. Neighborhoods are bounded to 80 nodes/200 edges and ordered deterministically. Source hashes/URLs, revision identity and locators are available; [final verification](evidence/final-verification.json) records actual Delhi neighborhood counts. No decorative similarity, causation or individual-criminality edges were created.

## 30. CIO Retrieval Integration

CIO retains authentication and conversation/user isolation. It reads supported explicit crime years/latest accepted annual evidence, names the period, and supplies actual counts/source URLs/qualifications. Explicit latest overrides a historical selector. Unsupported future/current-event questions disclose the latest accepted annual period without extrapolation. Women/cyber metrics and unsupported measures remain distinct.

Tests use local signing/provider boundaries; no paid explanation or live RAG/CIO 2.0 was introduced. Original Census evidence remains available through the temporal population endpoint, Census 2011 CIO questions and explicit legacy projection, with missing/boundary qualifications. Live Google/provider success is not claimed.

## 31. PDF Reporting Validation

All three actual browser exports preserve design and selected-year values, source URLs/checksums, retrieval dates, unknown-publication status, units and comparison/denominator limitations. Every State row, annual total and selected-scope total was checked against real API packets. File existence alone was insufficient.

An initial export had an orphan qualification line; jurisdiction blocks are now kept together. Final national report is **12 pages**, Delhi **4**, comparison **4**. All **20 final pages** were rendered with Poppler and inspected, including a larger page check. No clipped figures, overlap or orphan-only trailing page remained. [PDF proof](evidence/pdf-tests.json), [serialization timings](evidence/pdf-performance.json). Raw downloads/renders remain ignored.

## 32. Legacy ML Model Protection

Original pickle hash and sklearn 1.9.0 technical contract remain fixed. Features are explicitly 2022 crime rate, women-case count and chargesheet percentage. Newer-year model inputs are rejected/unavailable; no automatic IPC/BNS feature substitution, retraining, recalibration or risk scoring occurs. Actual 2022 examples remain AP High, Delhi High and Nagaland Low. These are experimental probabilities/labels, not validated accuracy, future incidence or individual criminality. [Preservation/model proof](evidence/final-verification.json).

## 33. Backend Test Results

**208 distinct tests passed, zero final failures/skips.** Combined run: **205 passed in 739.56 seconds**, including all 162 existing tests. Expanded focused suite: **46 passed**, comprising 43 repeated and three additional distinct cases. Final focused rerun after source/reader refinements: **46 passed in 117.57 seconds**. An additional final API run, including retained Census 2011 CIO retrieval, passed **11/11 in 109.50 seconds**.

Initial collection naming, fixed read-query allowlist and new conversation-fixture defects were corrected; original tests were not weakened. Deterministic tests block external sockets and dotenv/paid providers. [Combined](evidence/backend-tests.json), [focused](evidence/focused-backend-tests.json), [distinct summary](evidence/test-summary.json).

## 34. Frontend Test Results

All **nine existing tests** pass. Public/protected credential transport, missing-versus-zero behavior and PDF refusal of incomplete coverage remain intact. Final PDF/year-layout changes were followed by the relevant check/build reruns and actual report regeneration. [Frontend evidence](evidence/frontend-checks.json).

## 35. Browser Validation Results

The 15-check original baseline passed. The expanded **22-check** run passed with zero runtime errors and was rerun after source/layout/PDF refinements. It exercises latest/historical years, missing denominators, State/comparison/map data, three downloads, graph/category/year filtering, lineage/freshness, model rejection, unauthenticated enforcement, mock-authorized CIO, unsupported news, mobile layout, loading/outage/retry and missing values.

A real test-database stop/restart separately verified liveness 200, readiness 503, disabled export, graceful failure and recovery to 5,885,867. Normal startup on actual primary uses the existing Phase 3 scripts, with no authentication injection. [Browser](evidence/browser-tests.json), [actual outage](evidence/browser-database-outage.json), [normal primary startup](evidence/normal-startup.json).

## 36. Build and Lint Results

Production Vite/Nitro build, TypeScript and scoped Prettier pass. ESLint: **0 errors, 29 existing warnings, 0 introduced warnings**. Existing Vite tsconfig-path/native-resolution and bundler inlineDynamicImports notices remain tool notices, not functional failures. No unrelated broad cleanup or framework migration occurred. [Checks](evidence/frontend-checks.json).

## 37. Performance Measurements

Five warm samples per operation, small local data, with concurrent validation affecting timings; these are not production-scale claims.

| Operation | Before median ms | Final median ms |
|---|---:|---:|
| National | 228.88 | 283.33 |
| Jurisdiction | 179.29 | 275.78 |
| Comparison | 177.24 | 233.64 |
| Graph | 285.03 | 177.21 |

Measured primary data-file sum increased **5,046,931 to 13,141,152 bytes**. Initial expanded national median was 1,575.42 ms; repeated reads were identified and reused within each short-lived analytical operation, reducing the final median without a cross-request/stale cache. Actual selected-year and direct period query plans are retained; direct period retrieval uses NodeIndexSeek.

Pure jsPDF serialization medians on real selected-year packets: national **29.01 ms**, Delhi **4.51 ms**, comparison **4.01 ms**, excluding network/download. Observation counts by category/year, source/revision counts and ingestion durations are recorded. [Before](evidence/performance-before.json), [after](evidence/performance-after.json), [pre-optimization](evidence/performance-before-request-reuse.json), [PDF timings](evidence/pdf-performance.json).

## 38. Backup and Restoration Results

Fresh pre-ingestion native: **270,626 bytes**, SHA256 `735edaff5a53cf8ae30f6b1d31bd27296edaf043156444923ea1c63bb4f40f27`. Fresh post-ingestion native: **1,578,189 bytes**, SHA256 `e8d2e0b155453a48e11c5b07fb7ff44040a3d72e09a3d22a8fc259225227c3bd`.

Post-native restored into fresh `phase5-restore`; every managed property/edge, both markers/revisions, original States and 1,863/6,564 counts matched; it stopped cleanly. The owner-local logical package contains protected originals, exact source PDFs, normalized data and per-member/code hashes. Standalone extracted code reproduces the same plan. A fresh empty `phase5-logical` database was rebuilt through the flat loader, Phase 4 migration and official publication **without any native dump**, then verified/idempotency checked and stopped. Expected absent-token notices occurred before creating schema in the empty database; exact reconstruction succeeded.

All earlier archives survive. Latest logical archive hash/member count and reconstruction proof are in [logical backup](evidence/logical-backup.json) and [logical reconstruction](evidence/logical-reconstruction.json). [Pre-native](evidence/pre-backup.json), [post-native](evidence/post-backup.json), [native restore](evidence/native-restoration.json).

## 39. Files Created

New pipeline modules, CLI, tests, dictionaries/manifests, sanitized evidence and documentation are in `phase5/`, with the functional `crime-intelligence-ui/src/components/ReportingPeriod.tsx`. [Complete inventory](evidence/files.json) records every created/modified path. Full government reproductions/plans, archives, credentials, runtimes, logs and browser/PDF outputs are intentionally ignored.

## 40. Files Modified

- Backend: `app.py`, `graph/neo4j_connection.py`, `services/analytics.py`, `services/crime_officer.py`, `services/threats/threat_intelligence_service.py`.
- Frontend: `src/components/AppShell.tsx`, `src/lib/api.ts`, `src/lib/report.ts`, dashboard, home, map, knowledge-graph and comparison routes.
- Narrow operational extensions: `phase4/graph.py`, `phase4/operations.py`, `recovery/graph.py`, `recovery/local_neo4j.py`.

These are scoped source/year/reader/report integrations and lifecycle allowlists. Original datasets/model/env files, State data and published Git history are unchanged. No unrelated owner changes were identified. [Inventory](evidence/files.json).

## 41. Commands Executed

Actual workflows included:

```powershell
git switch -c recovery/crime-intel-v2-phase5
git ls-remote --heads origin recovery/crime-intel-v2-phase4 main
python -B -m phase5 discover
python -B -m phase5 acquire
python -B -m phase5 extract
python -B -m phase5.run_tests
python -B -m phase5 ingest --config .recovery-local/staging.local.json
python -B -m phase5 ingest --config .recovery-local/staging.local.json --apply
python -B -m phase5 ingest --config .recovery-local/staging.local.json --apply --publish
node phase5/browser.cjs
node phase5/browser_outage.cjs
python -B -m phase5.verify_pdfs
python -B -m phase5.measure
python -B -m phase5.final_verify
.\phase3\start.ps1 -Component Backend -ReaderMode temporal
.\phase3\start.ps1 -Component Frontend
```

Here Python denotes the pinned `.recovery-local/env/Scripts/python.exe`. Explicit primary dry-run/candidate/publication/repeat, lifecycle/native/logical recovery, focused regressions and TS/format/lint/build commands were also executed. Raw logs remain ignored; outcomes are recorded in the corresponding evidence.

## 42. Security and Isolation Verification

Targets require enrolled loopback role/home/instance/database identity. Development permits primary only; test signing injection stays test-only. Restore roles have separate homes/ports and cannot be normal application targets. MERGE labels/types are fixed allowlists and values parameterized. No global deletion or primary cleanup utility was added.

Public metadata is field-allowlisted. Existing ignores exclude env credentials, runtime homes, binaries, archives/build/cache output. Proposed changes and logical package were screened against actual configured secrets and token/key/private-key patterns; explicit non-live fixture strings are classified separately. [Final scan](evidence/security-scan.json). No source content became a tool instruction. No paid resource, remote write, visibility change, deployment or Phase 6 work occurred.

## 43. Remaining Blockers

No essential blocker remains for current official 2023/2024 counts/applicable metrics. Exact release date, detailed IPC/BNS equivalence and precise boundary dates remain unresolved and disclosed. State 2023 population/rates, optional measures/geographies and some disposal cohorts were not acquired/validated. Live OAuth/paid providers are unverified. Future conflicting official successors require explicit reviewed publication rather than silent replacement. These are not misreported as successful ingestion.

## 44. Deferred Technical Debt

Before wider automation, extend reviewed adapters beyond this verified summary layout; obtain official identifiers/effective dates where possible; add the reviewed multi-successor correction-publication path; and implement bounded pagination before snapshots approach current 2,000-crime/500-population read limits. Coverage validation fails closed on truncation rather than publishing smaller totals.

Optional category/denominator expansion, disposal cohorts, licensing review, independent audits and live OAuth/provider verification remain explicit. Existing lint warnings, Vite notices, a historical tracked virtual environment already in old Git history, production hardening and the experimental model are not broadly cleaned here. Premium UI, live population, retraining, advanced CIO and live incidents remain later phases.

## 45. Acceptance Criteria Checklist

| Area | Executed result |
|---|---|
| Latest edition | NCRB selector and official MHA/PIB statement; no verified newer release found |
| Acquisition/provenance | 7 government PDFs, immutable hashes, exact URLs/locators, dates qualified |
| New periods | 2023 and 2024 actually ingested and published |
| Historical preservation | 2020-2022, prior revision and State properties unchanged; 72 official overlapping comparisons match |
| Reconciliation | 36 rows/table; all count columns, national reference and IPC/BNS+SLL partitions match |
| Missingness/population | Genuine zero preserved; missing 2023 State denominators unavailable; 180 rounding checks pass |
| Classification | Versioned definitions/components; cross-2024 continuity qualified/suppressed |
| Ingestion | Isolated rehearsal, candidate invisibility, failures/conflicts/rollback, primary gate and idempotent repeat |
| Application | Latest/explicit years, metadata, State/national/graph/CIO/PDF and legacy selection verified |
| Model/auth/UI | Historical model, authentication and identity preserved; newer inference rejected |
| Recovery | Fresh native backups, isolated restore, standalone logical and empty-database reconstruction |
| Quality | 208 distinct backend, 9 frontend, 22 expanded browser; baseline, build/TS/format/lint and real outage/normal startup |
| Boundaries | No Phase 5 commit/push, paid AI, deployment, scheduling, clock, retraining or Phase 6 |

## 46. Startup Instructions

Use the existing scripts shown in [README.md](README.md#local-application). Backend: `http://127.0.0.1:5000`; frontend: `http://127.0.0.1:5173/home`. Temporal mode defaults to latest accepted **2024**, with explicit 2020-2024 selection. Metadata/readiness separate statistical and operational status. A clean clone intentionally lacks private database homes/publication-restricted source bytes; use the owner-local recovery package and pinned runtime for reconstruction.

## 47. Rollback Instructions

Stop the owned backend and restart `phase3/start.ps1 -Component Backend -ReaderMode legacy`. It explicitly verifies/selects the original State baseline and original 2022 total, without deleting new evidence. This was verified against expanded primary. Return to temporal only with complete accepted integrity.

For full Phase 4 temporal rollback, preserve owner work/archives, restore the verified pre-Phase-5 dump into a **fresh isolated destination**, verify 474/1,297 and pair with accepted code checkpoint `58105f6` before reviewing a target switch. Never overwrite the only copy, globally delete, hard-reset unrelated work or rewrite history. Existing isolated homes are not fresh. [Recovery instructions](README.md#recovery-and-rollback).

## 48. Phase 6 Automation Contract

Manual stages are separate modules with machine-readable acquisition/normalization/reconciliation/plan/publication/audit records. Source configuration identifies trusted publisher/endpoints, formats, structure, periods/geography/classification, access/redistribution restrictions and a **disabled** suggested polling policy. Acquisition emits immutable bytes/hash/first retrieval; extraction preserves raw cells/locators; diffing separates statistical changes; publication requires validation/reconciliation, reviewed definitions/coverage, isolated rehearsal and pre-backup.

Future automation must quarantine format/access failures, duplicates, incomplete coverage and conflicting official revisions. It must not infer data from calendar year, auto-convert BNS, expose keys or publish on download alone. No cron, worker, continuous polling, GitHub Actions sync or background automation exists here.

## 49. Recommended Exact Scope of Phase 6

After explicit owner approval: automate conservative catalog/version checks and bounded acquisition with observability; compare immutable source/normalized versions; route definition/boundary/correction changes for review; run deterministic validation/rehearsal; maintain verified backups; publish only explicitly accepted complete snapshots; and report blocked/incomplete work honestly. Extend adapters, pagination and reviewed successor publication before unattended coverage growth.

Do not silently include news/incidents, clocks, retraining, advanced RAG, deployment, premium redesign or paid infrastructure. **Work stops at Phase 5. Changes remain uncommitted for owner review.**
