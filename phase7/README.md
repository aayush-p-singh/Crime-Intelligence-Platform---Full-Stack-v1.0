# Crime-Intel 2.0 — Phase 7: Live Population Intelligence Engine

Operations and handoff guide for the Phase 7 demographic projection subsystem (`recovery/crime-intel-v2-phase7`).

## Prerequisites & Local Environment

- OS: Windows (repository root)
- Python: `.recovery-local\env\Scripts\python.exe` (Python 3.12.10)
- Database: Local Neo4j Community `5.26.34` on Temurin JDK 21 (managed by `recovery.local_neo4j`, primary bolt `127.0.0.1:17687`)
- Frontend toolchain: Node.js + Vite (`crime-intelligence-ui`, dev server `http://127.0.0.1:5173`)

## Authoritative Sources & Local Artifacts

- **National Default Series**: UN DESA Population Division *World Population Prospects 2024* (Medium Variant, 28th Edition, CSV.gz, stored locally in `.recovery-local/phase7/sources/286ac36bb1415e2e1ade03acfef0a29f0e4c087e2f78e38c48f50c5df89082bc.csv.gz`).
- **Sub-National Canonical & GoI Comparison Series**: MoHFW / National Commission on Population *Population Projections for India and States 2011–2036* (`July 2020`, `270`-page PDF, stored locally in `.recovery-local/phase7/sources/bf867a344d5eead958235dd03c75a3fc2a39187072f6ddedcbab3cc3720e8417.pdf`), canonical for all 36 State/UT projections and retained separately as the nationally consistent GoI comparison series.
- Tracked source metadata & manifests: `phase7/demographic_registry.json`, `phase7/manifests/acquisition.json`, `phase7/manifests/normalized.json`.

## Startup Sequence (Windows PowerShell)

1. Start primary Neo4j (`127.0.0.1:17687`) if not already running:
   ```powershell
   .recovery-local\env\Scripts\python.exe -B -c "from recovery.local_neo4j import start; print(start('primary'))"
   ```
2. Start Flask backend (`127.0.0.1:5000`, temporal reader mode):
   ```powershell
   .\phase3\start.ps1 -Component Backend
   ```
3. Start React frontend (`127.0.0.1:5173`):
   ```powershell
   .\phase3\start.ps1 -Component Frontend
   ```
4. Start CADE worker in source-checking-only mode (automatic publication disabled, maintenance disabled):
   ```powershell
   .\phase6\start.ps1 -Component Enable
   .\phase6\start.ps1 -Component Worker
   ```

## Phase 7 CLI Commands

All commands default to read-only or non-mutating dry-run unless explicitly authorized:

```powershell
.recovery-local\env\Scripts\python.exe -B -m phase7 plan
.recovery-local\env\Scripts\python.exe -B -m phase7 estimate --scope national
.recovery-local\env\Scripts\python.exe -B -m phase7 estimate --scope national --source mohfw-ncp-2020
.recovery-local\env\Scripts\python.exe -B -m phase7 dry-run --config .recovery-local/primary.local.json
.recovery-local\env\Scripts\python.exe -B -m phase7 verify --config .recovery-local/primary.local.json
.recovery-local\env\Scripts\python.exe -B -m phase7 status
.recovery-local\env\Scripts\python.exe -B -m phase7 cade-check
```

Authorized primary publication & revision rollback require explicit `--allow-primary` and a verified offline backup (`--with-backup`, or pre-created backup record):

```powershell
.recovery-local\env\Scripts\python.exe -B -m phase7 publish --config .recovery-local/primary.local.json --allow-primary --with-backup
.recovery-local\env\Scripts\python.exe -B -m phase7 rollback --config .recovery-local/primary.local.json --revision <demographicRevisionId> --allow-primary
```

## Read-Only Population API Endpoints

- `GET /api/population/national?source=un-wpp-2024-medium|mohfw-ncp-2020&at=<ISO-8601>` (defaults to `un-wpp-2024-medium`)
- `GET /api/population/jurisdictions?at=<ISO-8601>`
- `GET /api/population/jurisdiction/<state_name>?at=<ISO-8601>`
- `GET /api/population/series/<scope>?source=...&fromYear=2011&toYear=2036`
- `GET /api/population/metadata` (alias `/api/population/sources`)
- `GET /api/population/graph/<scope>?source=...`

## Verification & Testing

- Backend full regression (starts/stops isolated `test`, `temporal-test`, `cade-test` Neo4j instances; blocks external sockets):
  ```powershell
  # Ensure test, temporal-test, cade-test instances are running, then:
  .recovery-local\env\Scripts\python.exe -B -m phase7.run_tests
  ```
- Frontend build, lint, unit tests:
  ```powershell
  Set-Location crime-intelligence-ui
  npx tsc --noEmit
  npx eslint .
  node --experimental-strip-types --test tests/*.test.ts
  ```
- Browser validation against live `5000` + `5173`:
  ```powershell
  $env:NODE_PATH='<playwright-node-modules-path>'; node phase7/browser.cjs; node phase6/browser.cjs
  ```

## Shutdown & Rollback Notes

- Stop CADE worker cleanly before maintenance: `.\phase6\start.ps1 -Component Stop`.
- Stop local Neo4j cleanly: `.\phase3\start.ps1 -Component StopDatabase`.
- Demographic graph revisions (`ci:demographic-schema`, `owner="crime-intel-phase7-v1"`) are isolated from the accepted 2024 crime revision (`ci:revision:abd53079e2a11bcf8ab5de48cdbf2f9f`). Pre- and post-Phase-7 native backups and logical packages are stored in `.recovery-local/backups/`.
