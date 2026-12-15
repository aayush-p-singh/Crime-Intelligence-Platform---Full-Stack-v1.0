# CADE: owner-local autonomous synchronization

CADE is a standalone Python worker with a SQLite journal and OS-owned locks. Flask never starts a scheduler. The Phase 5 manual commands remain available. All commands below run from the repository root with the existing pinned Python:

```powershell
$CadePython = Join-Path $PWD '.recovery-local\env\Scripts\python.exe'
& $CadePython -B -m phase6 status
& $CadePython -B -m phase6 discover
& $CadePython -B -m phase6 dry-run --force-revision-check
& $CadePython -B -m phase6 history
& $CadePython -B -m phase6 candidates
```

`dry-run` may acquire immutable local evidence, validate it and save a candidate; it never publishes. Ordinary discovery reads the reviewed NCRB catalog, never derives reporting years from the clock. Unchanged checks do not stop Neo4j. Daily discovery and weekly revision checks are defaults in `registry.json`; intervals must be at least 60 seconds. Retries use bounded exponential backoff and jitter, with five retries before the next regular check. Catch-up performs one due check on resume, not a replay of every missed day.

Between full-body verification windows, supported ETag/Last-Modified conditions avoid redundant transfers. At the normal daily catalog/weekly source cadence the worker requests full bodies and checks actual hashes again, so stale server validators cannot indefinitely hide a revision. Reviewed structural signatures retain semantic headers and non-statistical notes while excluding changing statistical cells. A changed methodology checksum or unknown structure is quarantined until reviewed; merely unchanged numerical cells do not approve changed definitions.

## Worker and explicit publication policy

```powershell
.\phase6\start.ps1 -Component Enable
.\phase6\start.ps1 -Component Worker
.\phase6\start.ps1 -Component Status
.\phase6\start.ps1 -Component Stop
& $CadePython -B -m phase6 resume
.\phase6\start.ps1 -Component EmergencyStop
.\phase6\start.ps1 -Component Disable
```

Enabling with no switches permits discovery and validation only. Primary publication remains disabled. `Stop` sets cooperative cancellation; `EmergencyStop` also durably blocks subsequent runs until `resume`. Every publication checks cancellation within batches and before commit; a stopped transaction rolls back. SQLite retains execution checkpoints; the OS releases locks after a crash. A subsequent run classifies unfinished executions as interrupted and revalidates immutable evidence and current selection before attempting publication. It never trusts a stale PID/lease as lock ownership.

For persistence across sign-in, the owner may explicitly run:

```powershell
.\phase6\schedule.ps1 -Action Install
.\phase6\schedule.ps1 -Action Status
.\phase6\schedule.ps1 -Action Remove
```

This creates a current-user interactive, limited-privilege logon task, without a stored password or system service. Task Scheduler permission errors must be resolved by the owner; no elevation is silently installed. The worker runs while this machine and the owner session are available. It cannot check sources while the laptop is powered off. Its journal and next-check time persist; next launch performs bounded catch-up. The same worker can later run independently on an always-on server; hosting is outside Phase 6.

## Review and publication

```powershell
& $CadePython -B -m phase6 approve --hash <exact-plan-sha256>
& $CadePython -B -m phase6 reject --hash <exact-plan-sha256>
& $CadePython -B -m phase6 publish --hash <exact-plan-sha256>
& $CadePython -B -m phase6 retry
& $CadePython -B -m phase6 verify
```

The owner controls these local CLI commands through filesystem/session access. No network administrative endpoints or authentication bypasses are added. Existing application authentication and authorization remain unchanged. Approval binds the exact plan and protected source/registry hashes; altered evidence quarantines the candidate and clears approval. A catalog notice alone is never publishable. Reject such a notice by hash, or supply a reviewed collection registry through `--registry <owner-reviewed-file>` and validate an actual candidate first.

Stop and restart the worker after changing registry configuration; it validates one reviewed registry at startup rather than hot-loading edits during an active run.

Recognized source/adapter, compatible definitions, complete 36-jurisdiction coverage, reconciliation, no conflicts, isolated rehearsal, a fresh verified backup and unchanged accepted predecessor are all prerequisites. Corrections to accepted values and new classification/boundary definitions require exact-hash owner review. Unknown layouts, publishers, incomplete collections and discrepancies are quarantined. A checksum-only/formatting change is retained as source evidence and does not publish a statistical revision. Future table layouts beyond the recognized six/eight-column summary adapter need adapter review; no heuristic extraction or IPC/BNS equivalence is invented.

To permit actual primary publication, the owner must explicitly enable both the approved policy and a maintenance window:

```powershell
.\phase6\start.ps1 -Component Enable -AutomaticPublication -AllowMaintenance
```

**This switch is not enabled by default.** Neo4j Community requires an offline native dump. An eligible publication therefore stops the enrolled database cleanly, dumps it with the supported admin tool, verifies checksums, creates a hashed owner-local logical package and restarts the same instance in `finally`. During this maintenance the application reports database unavailability. No online-backup claim or live-store copy is made. Without maintenance permission publication is deferred/refused. Archives are retained without automatic pruning; all 13 protected earlier archives remain untouched.

Before publication CADE prepares/starts its enrolled `cade-rehearsal` copy if needed, logically reconstructs an empty copy, or advances a verified additive lineage. It stops a copy it started; an already running owner instance is left running. Rehearsal applies the exact candidate inside a real transaction, verifies it, then deliberately rolls it back and proves the predecessor remains unchanged. The primary transaction locks the selection marker and verifies the entire expected predecessor before writing; marker movement, new observations and provenance edges commit atomically. A competing publication or stale approval cannot splice snapshots. Previous revisions remain queryable with explicit `revision` filters.

## Data, state and observability

`phase6/registry.json` is the reviewed registry. `.recovery-local/phase6/` holds durable SQLite state, source artifacts, immutable plans, approvals/audit outcomes, recovery copies and logs. These files are ignored. Government originals and complete dataset reproductions remain owner-local while redistribution permission is unresolved. New code, registry metadata and sanitized evidence belong in `phase6/`.

The metadata endpoint retains its existing statistical fields and adds a public `synchronization` allowlist. Source health, worker heartbeat, attempts, successful checks, ingestion/publication, next check, pending reviews and failure classifications remain distinct. A successful check does not mean new data was published. A failed check does not invalidate the last accepted annual dataset. Public output excludes paths, credentials, stack traces and approval internals. Execution history is bounded to 500 runs and 2,000 audit events; candidate/source/revision evidence and backups are retained.

Observation reads use 256-row keyset pages ordered by immutable ID, pinned to one explicit revision, with independent coverage counts. No `LIMIT 2000/500` truncation remains. Each operation has an explicit 100,000-observation memory budget and metadata has a 10,000-item budget; exceeding a resource budget raises rather than returning partial totals. Public graph neighborhoods stay bounded. Snapshot/cursor indexes support the retrieval. Category/revision/source metadata also uses stable pages, and graph source neighborhoods select only evidence needed for the shown observations.

## Recovery and rollback

```powershell
& $CadePython -B -m phase6 rollback --revision <retained-revision-id>
```

Rollback is an explicit reviewed publication of a retained selection. It uses the same rehearsal/backup/maintenance gates and retains later observations and revisions. For an immediate application rollback, stop the worker, disable scheduling and restart the existing Phase 3 backend with `-ReaderMode legacy`. The original State projection and original model remain intact. For a full temporal restore, load a verified dump into a **fresh isolated** home and verify the intended checkpoint before any target switch. Never overwrite the only store or delete historical evidence.

An explicit accepted rollback also disables automatic publication so the scheduler cannot immediately undo the owner's selection. Re-enable publication deliberately after review. A crash after graph commit but before journal acknowledgement is reconciled against accepted observation values and definitions; it does not manufacture another identical statistical revision.

Logical recovery packages contain the protected originals, exact source artifacts, immutable full snapshot plans, trusted reconstruction code and per-member hashes. `phase6.recovery.reconstruct` validates the package and extracted implementation, then rebuilds an empty dedicated `cade-logical` database through the original flat loader and atomic temporal bootstrap; it does not load a native dump. Only owner-generated trusted packages may be executed. Credentials/database homes/virtual environments are excluded.

## Validation

`python -B -m phase6.run_tests` reuses all Phase 5 backend coverage and adds CADE tests. Start the enrolled flat/temporal/CADE test roles first. Synthetic future releases are explicitly labelled fixtures, acquired through a controlled test adapter and restricted to `cade-test`/rehearsal/restore/logical homes. They are never actual official data and cannot enter primary. Results, actual scheduler behavior, real official-source check, restoration and final checks are recorded in `evidence/` and `REPORT.md`.

No paid AI, public deployment, Phase 7 population clock, model retraining or UI redesign is included. Changes remain uncommitted for owner review.
