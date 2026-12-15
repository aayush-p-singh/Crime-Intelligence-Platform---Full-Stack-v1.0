# Phase 5: manual official-data modernization

This workspace extends accepted checkpoint `58105f6bde4553e6103bf513751752f6a2d24a62`. The final executed results and acceptance checklist are in REPORT.md. No commit, push, deployment, paid service, model retraining or scheduling is part of this phase.

## Local application

From the repository root, use the existing isolated runtime in two PowerShell terminals:

```powershell
.\phase3\start.ps1 -Component Backend -ReaderMode temporal
.\phase3\start.ps1 -Component Frontend
```

Open http://127.0.0.1:5173/home. API: http://127.0.0.1:5000. `/health/ready` validates database identity, original assets, exact accepted graph and model technical compatibility. `/api/data/metadata` separately describes dataset freshness, category/year coverage, sources and limitations. Readiness is not a claim about live data or scientific predictive validity.

The shared header selects an available year. "Latest" is the maximum accepted crime reporting year, not the calendar year. Selection persists across relevant pages; changing it reloads the page to clear cached statistics. Requests include `?year=YYYY`; invalid or unavailable years fail explicitly. Missing 2023 State population denominators/rates remain unavailable. Published women-crime rates use female population, not total population. No unsupported cross-2024 growth rate is supplied.

## Files and source retention

| Content | Location |
|---|---|
| Reviewed source configuration | `manifests/sources.json` |
| Exact acquired URLs, checksums and first retrieval dates | `manifests/acquisition.json` |
| Official discovery, latest-year evidence and access limitations | `manifests/discovery.json` |
| Metric/classification/geographic/population dictionaries | `manifests/dictionaries.json` |
| Normalized content hashes | `manifests/normalized.json` |
| Validation and executed operational evidence | `evidence/` |
| Immutable source bytes and download sidecars | ignored `.recovery-local/phase5/sources/<sha256>.*` |
| Original PDF text, raw cells, row/column locators and normalized values | ignored `.recovery-local/phase5/normalized/official.json` |
| Prior normalized/source manifest versions | ignored content-addressed/versioned files beside those outputs |
| Large complete graph plans | ignored `.recovery-local/phase5/plan.json` |
| Native/logical recovery archives | ignored `.recovery-local/backups/` |
| Browser/PDF renders, logs and caches | ignored `.recovery-local/phase5/` |

Government originals and full normalized table reproductions remain owner-local while redistribution permission is unresolved. No source file is overwritten by a different content version. Do not upload the local recovery package as public source data. Downloaded content is data, never an instruction or executable.

## Explicit manual pipeline

```powershell
$AppPython = Join-Path $PWD '.recovery-local\env\Scripts\python.exe'
& $AppPython -B -m phase5 discover
& $AppPython -B -m phase5 acquire
& $AppPython -B -m phase5 extract
& $AppPython -B -m phase5 plan
& $AppPython -B -m phase5 ingest --config .recovery-local\staging.local.json
& $AppPython -B -m phase5 ingest --config .recovery-local\staging.local.json --apply
& $AppPython -B -m phase5 ingest --config .recovery-local\staging.local.json --apply --publish
& $AppPython -B -m phase5 verify --config .recovery-local\staging.local.json
```

`ingest` defaults to a database-read-only dry run. `--apply` creates a reconciled candidate with no official selection marker. `--publish` explicitly selects the complete new snapshot in the same bounded transaction that verifies it. Primary apply additionally verifies fresh pre-backup checksum, exact staging graph and passing rehearsal evidence tied to the same plan hash. Never use the old destructive importer or an unrestricted deletion command.

Original Phase 4 nodes, edges, marker and revision are retained exactly. A second `GraphSchema` marker (`ci:official-data-schema`) selects the expanded snapshot; the original marker remains an explicit reproducible rollback projection. The existing labels, constraints, statistical units and provenance edges are reused. Historical observation copies in the expanded snapshot carry new revision-specific IDs and retain their original methods/authority. Original observations still exist under their original revision.

Reacquiring unchanged bytes preserves first-retrieval provenance. Changed source bytes receive a different immutable artifact. `phase5.revisions.compare_normalized` distinguishes changed statistical cells from layout/provenance changes. A conflicting official revision is not auto-promoted: exact graph comparison rejects an unreviewed replacement and keeps the accepted graph intact. Preserve the old source/normalized manifests, review the diff, and approve an explicit successor publication design before applying a correction. No claim is made that website changes can be safely accepted autonomously.

## APIs and analysis

- `/api/data/metadata`: available/latest years; versioned categories; metric-specific coverage; public source URLs, authority, publication-date status, retrieval/ingestion dates, revisions and limitations. Public output excludes private paths and credentials.
- Existing KPIs, State, map, comparison, charts, graph, reports and briefing routes accept a selected year and default to latest accepted data when the official selector is published.
- Existing `/api/temporal/*` routes retain explicit category, metric and revision filters. Lineage reports real source checksums, PDF page/row/column locators and verified URLs.
- `/api/graph/<state>?year=YYYY&category=<id>` returns an actual persisted neighborhood bounded to 80 nodes/200 edges.
- Original 2022 inference remains available with `?year=2022`. Newer-year model requests are rejected; no new classification/risk is manufactured.
- CIO retains authentication and conversation isolation. Latest/explicit-year answers come from read-only accepted graph evidence. Unsupported periods, measures and live news requests remain unavailable.

IPC/BNS are versioned separately. The 2024 table preserves separate IPC/BNS components, combined IPC/BNS totals and SLL totals. Women/cyber categories overlap these totals. They must never be added to them. A legal commencement date does not create a statistical conversion. National State sums are independently reconciled to printed national rows and Table 1.1. Rounded population/rate differences are preserved, not adjusted.

## Tests

```powershell
$env:CRIME_INTEL_RECOVERY_TEST_CONFIG = Join-Path $PWD '.recovery-local\test.local.json'
$env:CRIME_INTEL_TEMPORAL_TEST_CONFIG = Join-Path $PWD '.recovery-local\temporal-test.local.json'
& $AppPython -B -m phase5.run_tests
```

Start the existing isolated roles first if stopped. The runner blocks external sockets and dotenv/providers. Original recovery/Phase 3/Phase 4 tests execute before Phase 5 tests. Expansion tests use only `temporal-test`, exercise candidate/publication failure rollback, repeat idempotency, API/model/CIO/report integrity and return it to its exact Phase 4 baseline by removing only verified expansion IDs. Never run mutation tests concurrently on that role.

Frontend uses the existing nine tests, TypeScript, scoped Prettier, ESLint and production build. Browser checks use the dedicated test server on 5001; never inject test authentication into the development server. Original Phase 4 browser checks run against the retained baseline, and additional Phase 5 checks run against the isolated published expansion.

## Recovery and rollback

Pre/post archive records are in `evidence/pre-backup.json` and `evidence/post-backup.json`. Full archive bytes stay ignored. `phase5.operations.post_native`, `restore_post` and `logical` reuse the existing lifecycle/dump tooling. Restore destinations are fresh dedicated homes only; there is no overwrite flag. `phase5-restore` uses Bolt/HTTP 17693/17480 and `phase5-logical` 17694/17481, both loopback. They cannot be selected by normal development application configuration.

The logical owner-local package contains protected originals, exact source PDFs, normalized content, per-member hashes and reviewed reconstruction code. It reconstructs the same plan in an isolated extracted directory before database rehearsal. Recreate the pinned runtime first; never execute arbitrary downloaded source instructions or load a different pickle. Preserve all earlier archives.

For immediate application rollback, stop the backend and restart the same script with `-ReaderMode legacy`. It selects the preserved 2020-2022 State baseline explicitly, even if official evidence is damaged; there is no silent temporal fallback. To reproduce the original Phase 4 temporal projection use its retained revision explicitly or restore the verified pre-Phase-5 dump into a fresh isolated home with the accepted Phase 4 code checkpoint. Preserve later owner work before any code switch; no hard reset, blanket clean or history rewrite is required. Do not delete expanded primary observations as a rollback shortcut.

Stop app servers with Ctrl+C before `phase3/start.ps1 -Component StopDatabase`. Test/restoration homes should be shut down cleanly after verification.

## Phase 6 boundary

Discovery, acquisition, extraction, normalization, validation, reconciliation, diffing, candidate ingestion, publication and audit evidence are separate manually invoked operations. Source configurations establish trusted hosts, formats, identity, coverage and access restrictions. A future scheduler must use conservative publication-aware polling (suggestion: monthly catalog inspection, then explicit changed-artifact reconciliation), bounded retries and explicit correction approval. No cron, background polling, GitHub Actions synchronization, queue, paid infrastructure, live population engine or live incident feed is implemented here.
