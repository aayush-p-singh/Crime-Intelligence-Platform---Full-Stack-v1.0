# Crime-Intel Phase 4 operations

Read [ARCHITECTURE.md](ARCHITECTURE.md) for the model, units, identity/revision semantics and future ingestion contract, and [REPORT.md](REPORT.md) for executed results. Protected original data, model and original backups remain unchanged. No newer crime dataset, scheduler, live population engine, paid AI, remote push or deployment is part of this phase.

## Normal local application

Use the same isolated Python 3.12.10, Neo4j Community 5.26.34 and private Temurin 21 from Phase 2. No global service or Java configuration is needed. From repository root in separate PowerShell terminals:

```powershell
.\phase3\start.ps1 -Component Backend -ReaderMode temporal
.\phase3\start.ps1 -Component Frontend
```

Open http://127.0.0.1:5173/home. API is loopback 5000; readiness is `/health/ready`. The startup mechanism now verifies either the preserved legacy baseline or the complete temporal graph, and defaults to temporal mode. Missing/incomplete temporal evidence returns 503, never an implicit legacy success. Every response includes `X-Crime-Intel-Reader`; readiness includes `readerMode`. Auth and optional-service configuration remain as documented in Phase 3; paid AI remains disabled.

For reader rollback, stop the backend with Ctrl+C and restart with `-ReaderMode legacy`. No database mutation is needed. The existing State nodes retain all Phase 2 properties. Legacy graph mode explicitly states that it is a State-only projection, while temporal mode exposes real persisted statistical/provenance links. Stop the frontend with Ctrl+C. To stop primary cleanly after stopping Flask, use `.\phase3\start.ps1 -Component StopDatabase`.

## Database roles and isolation

| Role | Bolt / HTTP | Purpose |
|---|---|---|
| primary | 17687 / 17474 | Recovered local application, migrated only after passing rehearsal |
| test | 17688 / 17475 | Original flat-schema regression database; retained unchanged |
| restore | 17689 / 17476 | Original Phase 2 restoration evidence; retained |
| staging | 17690 / 17477 | Fresh pre-migration native restore and migration/logical rehearsal |
| temporal-test | 17691 / 17478 | Dedicated schema, transaction, conflict and synthetic-year tests |
| temporal-restore | 17692 / 17479 | Fresh post-migration native restoration rehearsal |

All bind 127.0.0.1 with separate generated credentials, instance markers and database-ID enrollment in ignored `.recovery-local`. The original controller is reused; only explicit role/port allowlists were extended. A normal development app accepts only primary; injected test auth/providers remain restricted to test environment and test roles. No normal application uses staging/restoration credentials.

## Generate, inspect and migrate

```powershell
$AppPython = Join-Path $PWD '.recovery-local\env\Scripts\python.exe'
# File-only dry-run: no connection or writes.
& $AppPython -B -m phase4 migrate
& $AppPython -B -m phase4 generate
& $AppPython -B -m phase4.manifest
# Read-only target-aware dry-run.
& $AppPython -B -m phase4 migrate --config .recovery-local\staging.local.json
# Explicit atomic apply; repeat verifies idempotency.
& $AppPython -B -m phase4 migrate --config .recovery-local\staging.local.json --apply
& $AppPython -B -m phase4 verify --config .recovery-local\staging.local.json
# Primary apply additionally requires passing rehearsal evidence and verified fresh pre-backup.
& $AppPython -B -m phase4 migrate --config .recovery-local\primary.local.json --apply
& $AppPython -B -m phase4 verify --config .recovery-local\primary.local.json
```

The canonical plan is rebuilt from protected originals and checked exactly, not trusted merely because its checksum agrees with itself. An optional `--plan <path>` must match that fresh reconstruction. The primary writer accepts no test/revision override. It checks the rehearsal gate, backup checksum and current staging verification before applying. DDL is separate; data/relationships/accepted marker commit atomically. Conflicts and unexpected content fail closed. Do not use the guarded original importer or an unrestricted delete command.

The existing Phase 2 `recovery verify/load` intentionally checks the exact flat-only database and therefore rejects an expanded primary graph. Use `phase4 verify-compatible` for startup or `phase4 verify` for temporal integrity. The original recovery commands and tests still work against their unchanged flat test/restore environments and protected reconstruction sources.

## Tests and browser validation

```powershell
& $AppPython -B -m recovery start --role test  # only when stopped
& $AppPython -B -m phase4 start --role temporal-test  # only when stopped
$env:CRIME_INTEL_RECOVERY_TEST_CONFIG = Join-Path $PWD '.recovery-local\test.local.json'
$env:CRIME_INTEL_TEMPORAL_TEST_CONFIG = Join-Path $PWD '.recovery-local\temporal-test.local.json'
& $AppPython -B -m phase4.run_tests
```

The runner preserves all 122 Phase 3/backend tests against the flat target and executes new Phase 4 tests against temporal-test. It disables dotenv/providers and blocks external sockets. A synthetic 2023 value and synthetic publication year are architecture fixtures only; tests verify they never enter primary and clean up only verified Phase 4-owned entities before reconstructing the canonical test graph. Do not run competing mutation suites on the same test role.

Frontend checks remain:

```powershell
Push-Location crime-intelligence-ui
node --experimental-strip-types --test tests/*.test.ts
node node_modules/typescript/bin/tsc --noEmit
node node_modules/eslint/bin/eslint.js .
node node_modules/prettier/bin/prettier.cjs --check src/routes/knowledge-graph.tsx
node node_modules/vite/bin/vite.js build
Pop-Location
```

Browser regression uses the same preinstalled Playwright/Edge tooling as Phase 3. Start `python -B -m phase4.e2e_server` on 5001, and the frontend with explicit `VITE_API_URL=http://127.0.0.1:5001`. Then run `node phase4/browser.cjs`. Run `node phase4/browser_outage.cjs` only when no other test is mutating temporal-test. The test server has an isolated real graph and a mocked trusted signing transport with random test-only keys; it is never a development auth bypass. No live Google/provider success is claimed. Original Phase 3 browser checks remain unchanged and were rerun against their flat target before checkpoint.

Stop the test backend, restart it with `--reader legacy`, and use the reader-switch browser check described by its script; then repeat in temporal mode. Normal application startup remains the Phase 3 mechanism above. External browser requests and paid providers are blocked/disabled during regression.

## Backups, restore and reconstruction

The fresh pre- and post-migration backup records are in `phase4/evidence/*-migration-backup.json`. Their actual archives and versioned manifests live under ignored `.recovery-local/backups`. They are separate from both original Phase 2 archives, which remain byte-identical. Native dumps require verified clean shutdown and are made with the preserved lifecycle controller/admin tooling. Each manifest records Neo4j/schema/migration versions, hashes, counts and reconciliation evidence.

```powershell
# Read-only verification first; then clean offline dump/restart.
& $AppPython -B -m phase4 backup-native --role primary --stage post
# A restore always requires a NEW, unused destination. It has no overwrite flag.
& $AppPython -B -m phase4 restore-native --role temporal-restore --archive <verified-dump> --manifest <matching-manifest>
& $AppPython -B -m phase4 verify --config .recovery-local\temporal-restore.local.json
# Logical archive with per-member hashes and standalone protected-source rebuild.
& $AppPython -B -m phase4.logical_backup
```

On this completed workstation `temporal-restore` is already occupied by the verified rehearsal. Do not repeat fresh restore into it. For a future incident, preserve the working copy and provision a separately reviewed fresh destination rather than overwriting its only copy. Pre-migration dump recovery uses the same isolated native restore process and the preserved legacy reader. Post-migration restoration is validated against every managed property/edge plus all legacy State properties.

Logical reconstruction verifies archive/member hashes and rebuilds the plan using packaged code and packaged protected inputs in an isolated extracted directory. That reconstructed plan is then applied to a separately verified staging baseline. Recreate the same pinned runtime, restore/reconstruct the legacy baseline through Phase 2 tools, then apply the canonical Phase 4 plan. Never load an untrusted serialized model from an unverified package.

For interrupted migration, the absence of a complete accepted marker keeps temporal reads unavailable. Rerun the default dry-run and inspect the result. Exactly matching unpublished partial owned entities may resume; conflicting or damaged published content requires investigation and a verified backup. Existing constraints may remain after a rolled-back data transaction. Primary rollback uses reader switching or a separately restored verified backup, not graph deletion.

## Read-only query examples

`GET /api/temporal/periods`; `GET /api/temporal/observations/delhi?year=2021&metric=registered_cases`; `GET /api/temporal/population/telangana?year=2011`; `GET /api/temporal/trend/delhi`; `GET /api/temporal/revisions`; `GET /api/temporal/lineage/<observation-id>`. Add an explicit accepted/retained revision ID for historical snapshot queries. Unknown years return no available observations, not zero. Unknown categories/metrics/identifiers fail validation. The API graph endpoint keeps its existing path `/api/graph/<state>`.

```cypher
MATCH (j:Jurisdiction {id:$jurisdictionId})-[:HAS_CRIME_OBSERVATION]->(o:CrimeObservation)
WHERE o.referenceYear=$year AND o.revisionId=$revisionId
RETURN o.metricType,o.categoryId,o.value,o.unit,o.availability;

MATCH (o:CrimeObservation {id:$observationId})-[:DERIVED_FROM]->(r:DatasetRevision)
      -[:BELONGS_TO_RELEASE]->(s:SourceRelease)
WHERE s.artifact IN o.sourceArtifacts
RETURN o.sourceLocator,r.id,s.artifact,s.contentSha256;
```

See the architecture decision and final report for scientific/provenance limitations, exact benchmark scope, lint warnings and deferred phases. No future-year fixture is real crime evidence. No schema migration establishes source certification or predictive validity.
