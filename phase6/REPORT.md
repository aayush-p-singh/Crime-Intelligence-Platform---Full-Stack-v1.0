# Phase 6: CADE implementation report

Verified locally on 15 December 2026, Asia/Kolkata. Operational commands and recovery details: [README](README.md). Source bytes, complete datasets, credentials, SQLite state, database homes and archives remain owner-local and ignored.

## 1. Status and executive summary

**Complete for the authorized owner-local CADE scope.** A standalone worker now performs durable scheduled discovery, immutable acquisition, validation, reconciliation, candidate review and gated publication through the existing temporal pipeline. Primary remains on actual official **2024** data: **5,885,867 total registered crimes; 441,534 crimes against women; 101,928 cybercrimes** across 36 jurisdictions. Its **1,863 nodes / 6,564 relationships** and accepted Phase 5 revision are unchanged.

The handoff worker checks sources; **automatic primary publication and maintenance are disabled**. No Phase 6 commit, push, public deployment, paid external AI call, model retraining or Phase 7 implementation occurred.

## 2. Architecture and rationale

CADE uses the pinned Python environment, a standalone worker, SQLite WAL with full synchronous commits, and Windows byte-range OS locks. No scheduler starts inside Flask. No Redis, Celery, broker, separate database service or privileged Windows service was added.

Phase 5 acquisition/extraction/reconciliation, normalized comparisons, Phase 4 identities/schema/validation, existing lifecycle controls and supported Community dump/load operations are reused. New code separates the journal, registry, layout recognition, pagination, successor planning, publication/recovery and worker/CLI. Existing Phase 5 manual commands remain available. [Implementation](engine.py), [journal](state.py), [publication](operations.py).

## 3. Scheduler configuration and executed behavior

Actual policy: daily catalog discovery (**86,400 seconds**), weekly source revision checks (**604,800 seconds**), bounded exponential backoff with jitter and five failed-source retries before the regular cadence. The loop checks due state every 30 seconds; an independent heartbeat covers long operations. Late startup performs one bounded catch-up, without replaying every missed interval.

Executed worker tests covered persistent restart state, stale run recovery, single-run exclusion, duplicate scheduler rejection, one-shot catch-up, cooperative shutdown and emergency stop. A real hidden owner-local worker was started, a second worker rejected by its OS lock, stopped cooperatively, and restarted with the final implementation. It remains running in source-checking mode. [Scheduler proof](evidence/scheduler.json), [actual worker](evidence/worker-runtime.json).

The current-user Task Scheduler integration is implemented but **not installed or claimed tested as an OS task**. Owner installation is explicit. This machine and user session must be available; the engine cannot run while the laptop is powered off. The enrolled primary database must be available for graph verification/publication; normal application/database startup remains in the existing Phase 3 scripts. Rehearsal copies are started/stopped automatically when needed.

## 4. Actual official-source discovery

The approved [NCRB catalog](https://www.ncrb.mha.gov.in/crime-in-india-table-content.html) listed **2024** as its highest reporting year; no newer listed release was found. All seven official source artifacts matched the accepted Phase 5 SHA256 values. The completed recheck received HTTP 304 responses for all seven after their actual bytes had been acquired and hashed. It returned **unchanged, zero database writes**. An initial Windows UTF-8 decoding error was corrected; its journal/quarantine history was retained and closed after artifact and structure revalidation.

Conditional requests verify the cached artifact hash. Regular daily/weekly full-body checks prevent indefinite reliance on stale ETag/Last-Modified metadata. Current source evidence was also checked against seven reviewed structural signatures and the exact approved methodology checksum. [Actual check](evidence/official-discovery.json), [structure verification](evidence/layout-verification.json), [registry](registry.json). Source reporting period, source publication date, retrieval, ingestion and local publication remain distinct. The official release date is still unresolved; a check timestamp is not substituted.

## 5. Automatic versus review-required policy

Publication requires approved government hosts/publisher/adapter, recognized structural headers, compatible definitions, valid units/missingness, complete State/UT coverage, numerical reconciliation, no conflicts, an exact isolated rehearsal, a fresh verified native/logical recovery prerequisite and the unchanged accepted predecessor. Primary publication additionally requires explicit enablement and permission for offline maintenance.

Corrections to accepted values, new classifications/boundaries and methodology changes require exact-plan-hash review. Unknown headers/layouts, unapproved publishers, incomplete data and discrepancies are quarantined. An approved registry can describe another recognized source collection; unknown layouts need technical review. No future table layout, legal equivalence or source URL is guessed from the calendar.

Approval binds immutable plan, source, registry and normalized evidence hashes; changed evidence invalidates it. A catalog notice alone cannot be approved as a publishable dataset. Formatting-only changes retain evidence without creating another accepted statistical revision. An explicit rollback disables automatic publication until deliberately re-enabled. [Policy gates](operations.py), [structural recognition](layout.py).

## 6. Successor revisions and pagination

Successor snapshots clone prior selected observations under deterministic revision identities, preserve every previous snapshot, add release lineage and a `SUPERSEDES` edge, and atomically move only the official selection marker. The original Phase 4 marker and State projection remain intact. A marker write lock plus exact predecessor comparison prevents stale or concurrent publication. Failures/cancellation before commit roll back candidate writes and selection together. An interrupted journal acknowledgement cannot cause identical accepted statistics to be republished.

Crime/population reads now use **256-row ID keyset pages**, pinned to one immutable revision, with independent coverage counts. Public chronological ordering is preserved after retrieval. Snapshot/cursor range indexes are used in actual query plans. Categories, revisions and source metadata are also paginated; graph neighborhoods include the evidence needed for shown observations. [Query plans](evidence/pagination-query-plans.json).

The isolated retained correction was read through final code: **3,384 crime observations and 828 population observations**, beyond both former limits, without omissions/duplicates and with exact national aggregation. Resource budgets are explicit: 100,000 observations per operation and 10,000 metadata items. Exceeding them raises; no partial total is returned. These are local bounded-memory protections, not an unlimited-scale claim.

## 7. Actual primary state

Primary still verifies the accepted Phase 5 plan, **36 original State nodes/properties**, 14 categories, 11 releases, two revisions and the original historical totals. The actual latest reporting year is **2024**, not the simulated year or current calendar year. Zero synthetic entities entered primary. The original model remains byte-identical and uses its historical 2022 feature contract; newer-year predictions remain rejected. [Preservation](evidence/preservation.json), [live API](evidence/primary-api.json).

## 8. Simulated synchronization lifecycle

Controlled CSV acquisition reused the trusted-host/signature/hash/numeric adapters and checked 36 rows plus national sums for 20 synthetic future periods. **2044 and its numbers are test fixtures, never actual official statistics.** The dedicated CADE homes began from a fresh Phase 5 restore.

Executed stages included candidate creation, exact rolled-back rehearsal, backup prerequisite refusal, primary synthetic rejection, first successor publication, repeat with zero writes, a correction to 20 accepted cells, refusal without approval, exact-hash approval and a second successor publication. Historical snapshots remained queryable. Atomic failure and cancellation preserved the correction. The coordinator then rehearsed, backed up and published an explicit rollback, retaining all successor entities. Final selected test data returned to the preserved 2024 baseline.

The isolated corrected cumulative graph contained **10,291 nodes / 38,627 relationships**. Current-source and retained-snapshot pagination/aggregation were reverified. [Lifecycle proof](evidence/simulated-lifecycle.json).

The coordinator discovery-to-candidate/dispatch boundary and post-commit stale-journal boundary also have controlled tests. Their publication transport/commit boundary is explicitly mocked; real publication, failure, coordinator rollback, restoration and reconstruction are separately executed database evidence. No mock is represented as a new actual government release.

## 9. Failure, restart, locking and recovery

SQLite stores source results, run IDs/stages/outcomes, candidates, exact approvals, attempts/retry times, schedule state and bounded structured audit history. OS locks release after a process crash; unfinished runs are classified interrupted on the next owned execution. Duplicate acquisition/publication does not follow from a stale lease or reloader.

Tests cover source outages, invalid signatures, unknown catalog/table headers, missing coverage, altered approved evidence, rejection, restart persistence, scheduler/run exclusion, retry/backoff, cancellation and emergency stop. A real database outage separately produced liveness **200**, readiness **503**, disabled export, and successful recovery to the accepted total. [Outage](evidence/browser-database-outage.json).

An actual stopped rehearsal role was automatically started, aligned to the verified lineage, rehearsed without committing its candidate, and shut down afterwards. Fresh enrollment validation is tested to occur after initial database identity enrollment. [Rehearsal lifecycle](evidence/rehearsal-runtime.json).

## 10. Backup and restoration

Native backups use supported offline Community dump operations after a verified clean stop, followed by restart in `finally`. Unchanged checks do not stop the database. Owner-local logical archives include protected originals, exact source artifacts, immutable plans, current reconstruction code, journal evidence and per-member hashes; credentials, environments and database homes are excluded. All new archives are retained; none of the 13 protected earlier archives was removed or changed.

The corrected simulated graph was restored into a fresh native destination and verified exactly. Its first single-transaction logical reconstruction exceeded the isolated Community instance's **179.2 MiB transaction-memory limit**; the failed transaction rolled back. Reconstruction now stages the known plan in **128-row transactions**, validates exact partial-state resumability, and creates both selection markers atomically last. The preserved recovery destination was resumed successfully, without deleting a store or using a native dump for logical reconstruction. Extracted packaged code and all member hashes were checked. [Recovery proof and exact archive hash](evidence/recovery-resume.json).

Native restoration and logical reconstruction prove the corrected cohort; the subsequent accepted-selection rollback is separately verified and preserves that cohort. No Community online-backup claim is made.

## 11. Tests and regression results

- Final complete backend run: **244 passed, zero failures/skips, 493.89 seconds**, including all 208 accepted Phase 5 tests.
- Focused additions and final reruns bring coverage to **253 distinct passing backend tests**, with no outstanding failures/skips. Counts use unique node IDs, not summed repeat runs.
- Frontend: **9 passed**. TypeScript, scoped formatting and production build passed. ESLint: **0 errors, 29 existing warnings, 0 introduced warnings**. Final status wording was followed by another production build/format check.
- Browser: **22 preserved checks + 7 CADE checks = 29 distinct passing checks**, plus the real database outage/recovery operation. All three downloaded PDF scopes matched selected-year totals, every State row and source checksums; the existing renderer was unchanged.

The initial full run exposed chronological-order regressions and the reconstruction memory limit. These were corrected. One obsolete Phase 4 assumption that primary contained no post-2022 data was replaced with exact primary preservation and synthetic-exclusion assertions. A later new test's import/monkeypatch fixture issue was fixed. Existing statistical/authentication assertions were not weakened. [Counts](evidence/test-summary.json), [full run](evidence/backend-tests.json), [focused boundaries](evidence/final-boundary-tests.json), [frontend](evidence/frontend-checks.json), [browser](evidence/browser-tests.json), [CADE browser](evidence/browser-cade.json), [PDF regression](evidence/pdf-regression.json).

## 12. Frontend and API changes

The existing source panel now shows CADE state, worker status, successful source check, local accepted publication, next check, pending review and synchronization warnings. Existing layout, colors, framework and motion are retained. Official source publication dates remain separate from local data publication dates.

Metadata adds a public synchronization allowlist, including in explicit legacy mode. It excludes credentials, paths, stack traces, raw approvals and administrative internals. Statistical freshness and operational health are separate. Historical observation responses identify the actual requested revision, and CIO reply/source retrieval shares a pinned snapshot. Administrative controls remain owner-local CLI operations; no public publish endpoint or authentication bypass was added.

## 13. Preservation and security

All six original datasets/notebook/model assets and all **13** protected archive checksums match the accepted baseline. Original State data, accepted observations/revisions and source provenance remain exact. Raw government PDFs, full dataset reproductions, runtime state and backups remain ignored. The proposed files and logical recovery packages were screened against configured secret values and private-key/provider-key/JWT/literal-secret patterns; only explicit non-live fixtures are classified separately. Final results: [security scan](evidence/security-scan.json), [preservation](evidence/preservation.json).

No paid external provider call, public deployment, source access bypass, privileged service/task installation, remote write or Phase 7 work occurred. Existing authentication/CORS boundaries remain; the additional test origin and signing transport are isolated to the loopback test server.

## 14. Files and material decisions

New modules, registry, CLI, Windows controls, tests and sanitized evidence are under `phase6/`. Narrow existing changes add keyset reads/query allowlists, CADE-compatible verification, conditional acquisition/reusable extraction, revision-aware metadata/readers, dedicated role allowlists, two UI source/status integrations and the updated Phase 4 preservation assertion. [Complete file inventory](evidence/files.json).

Material decisions: one owner-local worker; SQLite rather than another service; no unattended primary writes by default; exact-hash review; full-body verification despite HTTP validators; semantic structural gates; atomic accepted selection; native maintenance rather than unsafe live-store copies; bounded reconstruction; no automatic archive pruning.

## 15. Limitations and remaining debt

No current local acceptance blocker remains. Unknown future layouts/classifications/methodologies require review; this engine deliberately does not claim every future NCRB format is already supported. A reviewed collection registry is needed for newly approved endpoints/periods. Primary database availability and correct enrollment remain prerequisites; ambiguous/stale database lifecycle state must be investigated rather than blindly restarted or overwritten.

Task Scheduler installation and always-on hosting are not verified deployments. Live OAuth/paid providers remain outside this phase. Source release dates, some population denominators/boundary details and existing Vite notices/29 lint warnings remain documented Phase 5 limitations. Larger snapshots may require scoped aggregation and transaction-resource tuning beyond the tested bounded workload. The application continues to distinguish unavailable values, qualified historical joins and experimental predictions.

## 16. Exact owner actions

The application is available at `http://127.0.0.1:5173/home`; primary and the source-checking worker remain running. Publication/maintenance are disabled. Use `phase6/start.ps1 -Component Status` and the CLI `history`/`candidates` commands. After a machine restart, start the enrolled application/database through the existing Phase 3 commands and launch the worker, or explicitly install the current-user logon task as documented.

For eligible primary writes only after reviewing the policy and accepting downtime, run `phase6/start.ps1 -Component Enable -AutomaticPublication -AllowMaintenance`. Review-required candidates still need `approve --hash <exact SHA256>` followed by `publish --hash <exact SHA256>`. `EmergencyStop` blocks further runs; `resume` clears it. No further Codex implementation is needed for these existing operational controls. [Exact commands](README.md).

## 17. Rollback

Stop/disable the worker first. Use the CLI `rollback --revision <retained ID>` for a gated, backed-up selection rollback; it preserves all revisions and disables automatic re-promotion. For immediate application fallback, restart the Phase 3 backend in explicit `legacy` mode. For full recovery, restore a verified archive into a fresh isolated destination and verify it before reviewing any target switch. Never overwrite the only store, globally delete evidence or hard-reset owner work. [Recovery instructions](README.md#recovery-and-rollback).

## 18. Recommended Phase 7 scope

After explicit owner authorization: improve authoritative population/reference snapshots, denominator coverage, projection methods and boundary compatibility, then design any population clock as a clearly labelled projection distinct from observed Census values. Keep it separate from crime incidence, legacy model features and source publication dates. Model retraining, CIO modernization, incident feeds, deployment and premium UI remain their later phases. **Phase 6 changes are uncommitted for owner review; work stops here.**
