# Crime-Intel Phase 2 historical foundation

This directory reconstructs retained historical data in isolated local **Neo4j Community 5.26.34**, using **CPython 3.12.10**, Neo4j Python driver **6.2.0**, and private **Temurin JDK 21.0.13.1+2**. It does not start Flask, alter the frontend, use historical Aura credentials, retrain models or spend AI API credits.

## Preservation and layout

- Baseline HEAD: `42804a128e70de92db66e8ddbcce6430c9c17384`.
- Branch: `recovery/crime-intel-v2-phase2`. No commits/pushes are performed by the tooling.
- Original six assets are checksum-verified before reconstruction/import/verification.
- `artifacts/`: deterministic recovered data, lineage, correction/quality reports and checksum manifests. Checked-in, reviewable historical evidence.
- `tests/`: unit + separately gated Neo4j integration tests.
- `../.recovery-local/`: ignored tools, fresh Python, credentials, three separate database homes and backups. Never commit this directory.
- `logs/`: ignored operational/test logs. Share sanitized summaries, not raw machine-local configuration.
- The broken historical backend `.venv` remains untouched and tracked. Ignore additions do not untrack existing files.

Read [DATA_DICTIONARY.md](DATA_DICTIONARY.md) for field semantics and [DEFERRED.md](DEFERRED.md) for explicit scope boundaries. The original destructive importer now exits before importing dependencies or opening a connection. There is no bypass flag. Its original body remains below the guard and in Git.

## Recreate the toolchain

From repository root in PowerShell:

```powershell
.\recovery\bootstrap.ps1 -WithTests
$Phase2Python = Join-Path (Get-Location) '.recovery-local\env\Scripts\python.exe'
& $Phase2Python -I -B recovery\environment_probe.py
& $Phase2Python -B -m recovery assets
& $Phase2Python -B -m recovery generate
& $Phase2Python -B -m recovery load
```

Network access is needed for first-time official archive/package downloads. Publisher archive checksums are pinned in toolchain-lock.json. Runtime and test lockfiles include exact versions and distribution hashes. The original backend requirements.txt is not changed. Gunicorn is pinned conditionally for non-Windows but is not validated as a Windows server.

The script sets no global PATH, Java or Windows service configuration and does not register managed Python. It restores its process-local uv variables. Run again to verify archives and synchronize the environment. The old `.recovery-local/venv` was an initial unused attempt pointing at the inaccessible system interpreter; `.recovery-local/env` is the validated managed environment.

Compatibility deviation: historical PyAV 18.1.0 is publisher-yanked for a double-free defect; recovery pins 18.1.1. Source: https://pypi.org/pypi/av/18.1.0/json. Transitive versions are resolved in the locks and runtime-checked. The original scikit-learn 1.9.0 model is preserved. Its trusted hash-gated isolated probe blocks Python socket connections and excludes provider credentials; a joblib/NumPy deprecation is recorded, not concealed.

## Local instances

| Role | Bolt port | HTTP port | Database | Purpose |
|---|---:|---:|---|---|
| primary | 17687 | 17474 | neo4j | Validated historical recovery |
| test | 17688 | 17475 | neo4j | Explicit integration tests only |
| restore | 17689 | 17476 | neo4j | Separate native restore rehearsal |

All interfaces bind 127.0.0.1. HTTPS is disabled for loopback-only development; authentication is required. No firewall rules are added. Anonymous Neo4j usage reporting is explicitly disabled. Each instance has a separate full server home and generated credentials. Community's standard `neo4j` database name is explicit in every driver session. Distinct instances provide isolation rather than unsupported extra Community databases.

To initialize a **fresh** role (refuses to overwrite any existing home/config):

```powershell
& $Phase2Python -B -m recovery prepare --role primary
& $Phase2Python -B -m recovery start --role primary
```

Do not repeat prepare on an existing home. Start uses the private JDK and compiles a small local lifecycle controller against the pinned server. The controller starts the actual CommunityBootstrapper and calls its stop method on an instance-specific local stop request. It adds no network endpoint or graph objects. Windows process windows are hidden; no Windows service is installed. Failed/timeout startup must be investigated in the instance logs before retrying; never kill an unrelated process or reset its state marker blindly.

Enrollment records the actual database ID after startup. Loader checks local marker, database ID, exact server version and Community edition. A loopback URI alone is not sufficient authorization. Configuration templates are in recovery.env.example; generated private JSON configs are deliberately separate from both original .env files. Do not use generated local credentials in production.

## Load and verify

```powershell
# File-only dry-run: no database connection or writes.
& $Phase2Python -B -m recovery load
# Target-aware dry-run: read-only conflict check.
& $Phase2Python -B -m recovery load --config .recovery-local\primary.local.json
# Explicit writes to the enrolled local instance only.
& $Phase2Python -B -m recovery load --config .recovery-local\primary.local.json --apply
& $Phase2Python -B -m recovery load --config .recovery-local\primary.local.json --apply
& $Phase2Python -B -m recovery verify --config .recovery-local\primary.local.json
```

Input must exactly equal a fresh deterministic reconstruction from protected originals, not merely have a self-consistent hash. Loader rejects any unexpected existing nodes/properties/relationships or a different managed dataset. Revisions require a separately reviewed migration; arbitrary edits are not upserted silently.

The unique State.name constraint is DDL and is created in a separate transaction after preflight. All 36 data rows and post-write reconciliation execute in one managed write transaction with bounded retries/timeouts. Any data failure rolls back all row changes. A newly created empty constraint may remain after a failed initial import; this does not constitute a partial historical data baseline. Existing complete identical data is safe to repeat.

No DELETE is used by the recovery loader. No stored relationships, riskLevel, current estimates, temporal nodes or vector indexes are invented. Native node identity is not claimed identical to the deleted Aura database.

## Tests

```powershell
& $Phase2Python -B -m recovery prepare --role test  # Fresh role only.
& $Phase2Python -B -m recovery start --role test
$env:CRIME_INTEL_RECOVERY_TEST_CONFIG = Join-Path (Get-Location) '.recovery-local\test.local.json'
& $Phase2Python -B -m recovery.run_tests
Remove-Item Env:\CRIME_INTEL_RECOVERY_TEST_CONFIG
```

Without the explicit test config, four integration tests skip. A primary/restore config is rejected for integration tests. Tests use no historical credentials and never invoke the original importer beyond verifying its early exit. The runner disables dotenv loading, removes provider variables, blocks external sockets, and injects fakes in the retained executive-briefing suite. Test instance data is retained, not globally cleared; reruns are idempotent.

## Stop, offline dump and isolated restore

```powershell
& $Phase2Python -B -m recovery stop --role primary
& $Phase2Python -B -m recovery backup-native --role primary
```

Stop requests the server's own shutdown, waits for process exit, and requires a fresh `Stopped.` log record. Dump refuses unless clean shutdown is recorded; Neo4j additionally enforces its store lock. Community offline dump is used, **not online Enterprise backup**. Underlying command is `neo4j-admin database dump neo4j --to-path=<fresh timestamped directory>` via the pinned AdminTool/private JDK.

The JSON result supplies archive and manifest paths. Verify the manifest checksum, then use a **fresh unused restore role**:

```powershell
& $Phase2Python -B -m recovery prepare --role restore
& $Phase2Python -B -m recovery restore-native --archive <archive-path> --manifest <manifest-path>
& $Phase2Python -B -m recovery start --role restore
& $Phase2Python -B -m recovery verify --config .recovery-local\restore.local.json
& $Phase2Python -B -m recovery stop --role restore
```

Restore has no overwrite flag, accepts only the restore role, and refuses a used destination. The primary recovery store is never overwritten for testing. Native dump contains user database data/schema, not the system authentication store or plaintext configuration. It transfers the database ID; the separate restore server is enrolled independently.

## Logical recovery and off-device copies

```powershell
& $Phase2Python -B -m recovery backup-logical
```

The logical ZIP includes all six original assets, recovery code/Java controller, deterministic data, documentation and dependency/toolchain locks. It excludes local configs, passwords, database homes and logs. A checksum manifest and ZIP CRC check are produced. The model inside is trusted owner-controlled material; do not deserialize replacement/untrusted artifacts.

Keep the validated native dump, its manifest, logical ZIP and its manifest on an owner-controlled off-device medium. Check SHA-256 after copying and periodically rehearse restoration. No upload is automated or authorized. Native backup alone does not preserve this application's source/model; keep both forms.

## Rollback

1. Stop only these recovery roles using the commands above; original services/configuration were never redirected.
2. Preserve the native/logical archives and manifests before any cleanup.
3. Keep or archive recovery/ and .recovery-local/ rather than deleting originals.
4. Review the small original-importer guard diff before reverting it; restoring the old importer would re-enable global deletion.
5. Remove only the Phase 2 ignore entries if desired. Existing tracked .venv files were not untracked.
6. To change branches, first preserve these uncommitted Phase 2 changes through the owner's chosen normal Git workflow. Do not reset, clean, stash or rewrite history blindly.

There are no production configuration changes to roll back. Native archives are version-pinned; use the same verified version for restoration before attempting upgrades.

## Official compatibility references

- https://neo4j.com/release-notes/database/
- https://neo4j.com/docs/python-manual/current/install/
- https://neo4j.com/docs/operations-manual/current/installation/windows/
- https://neo4j.com/docs/operations-manual/current/backup-restore/offline-backup/
- https://docs.astral.sh/uv/guides/install-python/
- https://pypi.org/project/scikit-learn/1.9.0/

Future architecture is documentation only in DEFERRED.md. Stop at Phase 2; Phase 3 requires owner approval.
