# Executed command record

All commands ran from the repository root unless an instance home was explicitly supplied by the local controller. No command pushed Git history, started Flask, ran training, provisioned Aura or called Sarvam/Gnani APIs.

## Preservation / source inspection

```powershell
git --no-optional-locks status --short
git branch --show-current
git rev-parse HEAD
git branch --list 'recovery/*'
git switch -c recovery/crime-intel-v2-phase2
git --no-optional-locks diff --stat
git --no-optional-locks diff -- crime-intelligence-platform/graph/import_data.py
```

SHA-256 checks were calculated with Node crypto initially, then recovery.assets.verify_originals. Historical .venv METADATA, package manifests, source files, relevant ports, available interpreters and Java were inspected read-only. Official package/archive metadata requests and downloads were made using HTTPS to PyPI, GitHub/Astral, Eclipse Adoptium and Neo4j. Download URLs/checksums are in toolchain-lock.json and artifacts/package-metadata.json.

## Environment

```powershell
$env:UV_PYTHON_INSTALL_DIR = Join-Path (Get-Location) '.recovery-local\python'
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.recovery-local\uv-cache'
& '.\.recovery-local\tools\uv\uv.exe' python install 3.12.10 --no-bin --no-registry
& '.\.recovery-local\tools\uv\uv.exe' venv '.recovery-local\env' --python 3.12.10 --managed-python --seed
& '.\.recovery-local\tools\uv\uv.exe' pip install --python '.recovery-local\env\Scripts\python.exe' -r recovery\requirements-test.in
& '.\.recovery-local\tools\uv\uv.exe' pip compile recovery\requirements-runtime.in --python '.recovery-local\env\Scripts\python.exe' --generate-hashes --output-file recovery\requirements-runtime.lock --quiet
& '.\.recovery-local\tools\uv\uv.exe' pip compile recovery\requirements-test.in --python '.recovery-local\env\Scripts\python.exe' --generate-hashes --output-file recovery\requirements-test.lock --quiet
.\recovery\bootstrap.ps1 -WithTests
$Phase2Python = Join-Path (Get-Location) '.recovery-local\env\Scripts\python.exe'
& $Phase2Python -I -B recovery\environment_probe.py
& $Phase2Python -I -B recovery\model_probe.py
```

Initial system-interpreter venv attempt was superseded by the local managed environment. The historical broken environment was not reused. Publisher-yanked av 18.1.0 was replaced with av 18.1.1 in the new environment and new specification; no original dependency file changed.

## Data / database

```powershell
& $Phase2Python -B -m recovery generate
& $Phase2Python -B -m recovery assets
& $Phase2Python -B -m recovery load
& $Phase2Python -B -m recovery prepare --role primary
& $Phase2Python -B -m recovery start --role primary
& $Phase2Python -B -m recovery load --config .recovery-local\primary.local.json
& $Phase2Python -B -m recovery load --config .recovery-local\primary.local.json --apply
& $Phase2Python -B -m recovery load --config .recovery-local\primary.local.json --apply
& $Phase2Python -B -m recovery verify --config .recovery-local\primary.local.json
& $Phase2Python -B -m recovery prepare --role test
& $Phase2Python -B -m recovery start --role test
```

The initial target check exposed use of a Query object inside a managed transaction; corrected to transaction strings plus unit_of_work timeout before any row was written. Initial dry-run observed zero nodes. The first successful import produced 36; repeats retained 36 and zero relationships.

## Tests

```powershell
# First file/unit/briefing run: 43 passed, 4 integration tests skipped without explicit config.
& $Phase2Python -B -m recovery.run_tests
$env:CRIME_INTEL_RECOVERY_TEST_CONFIG = Join-Path (Get-Location) '.recovery-local\test.local.json'
& $Phase2Python -B -m recovery.run_tests
```

Subsequent runs: 48 passed after Census coverage test; 50 passed after offline-backup refusal tests. Final run and exact collected/pass/fail/skip counts are in artifacts/test-results.json. Five integration functions in the final suite run only against the separate test role. The runner also executes the retained ten executive-briefing tests with dotenv/external sockets disabled.

## Backup / restore / final evidence

```powershell
& $Phase2Python -B -m recovery stop --role primary
& $Phase2Python -B -m recovery backup-native --role primary
& $Phase2Python -B -m recovery prepare --role restore
& $Phase2Python -B -m recovery restore-native --archive .recovery-local\backups\native-primary-20261207T193746009654Z\neo4j.dump --manifest .recovery-local\backups\native-primary-20261207T193746009654Z\manifest.json
& $Phase2Python -B -m recovery start --role restore
& $Phase2Python -B -m recovery verify --config .recovery-local\restore.local.json
& $Phase2Python -B -m recovery start --role primary
& $Phase2Python -B -m recovery.record_evidence
& $Phase2Python -B -m recovery stop --role restore
& $Phase2Python -B -m recovery stop --role test
& $Phase2Python -B -m recovery generate
& $Phase2Python -B -m recovery backup-logical
```

Timestamped filenames are UTC; the work's user-facing date is 8 December 2026 in Asia/Calcutta. First console-control shutdown attempts were unsuccessful; owned initial processes were closed and their stores recovered on restart. Neo4j refused an attempted dirty-store dump. That directory has no valid dump manifest and is not the backup used. The subsequent controller's explicit CommunityBootstrapper.stop was verified in logs; only the clean dump above was restored.

Private Java uses a small compiled lifecycle controller and AdminTool. No system Java replacement, Windows service install or firewall change was made. Additional read-only verification inspected SHOW SETTINGS, constraints, exact graph properties, package imports, Python syntax, archive contents, hashes, ignored paths and final Git status.
