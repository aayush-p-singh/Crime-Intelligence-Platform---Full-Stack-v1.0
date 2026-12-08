# Crime-Intel Phase 3 local application

The running application uses recovered **2020-2022 historical registered-crime data**. No live crime/news ingestion or validated future forecasting is available. See [REPORT.md](REPORT.md) for results, limitations and the Phase 4 boundary; [CONTRACT.md](CONTRACT.md) documents endpoints, units and security.

## Start on Windows

Use the existing isolated Python 3.12.10 environment and Phase 2 private Neo4j/JDK installation. First-time reconstruction remains documented in [recovery/README.md](../recovery/README.md). Do not use or repair the historical tracked backend `.venv`.

From repository root, open two PowerShell terminals:

```powershell
# Terminal 1: verify/reuse or start primary, then Flask on loopback 5000.
.\phase3\start.ps1 -Component Backend

# Terminal 2: frontend on loopback 5173, explicitly using API 5000.
.\phase3\start.ps1 -Component Frontend
```

Open http://127.0.0.1:5173/home. Liveness: http://127.0.0.1:5000/health/live. Readiness: http://127.0.0.1:5000/health/ready. Readiness verifies the enrolled database, all recovered fields, unique constraint, protected asset hashes and model compatibility. Optional AI and authentication availability do not block public historical pages.

Ctrl+C stops each foreground application. Stop the database cleanly after stopping Flask:

```powershell
.\phase3\start.ps1 -Component StopDatabase
```

The startup script was executed successfully against the existing primary instance. It loads **no backend `.env`**. It copies only existing public frontend Supabase URL/anon-key settings into ignored `.recovery-local/auth.local.json` when absent. Original environment files are unchanged. It does not create a signing key, local authentication bypass, service or global configuration.

## Configuration

| Setting | Development | Tests / restrictions |
|---|---|---|
| `CIP_ENV` | `development` | `test` permits only enrolled test-role database; production fails closed in this local phase |
| `CIP_RECOVERY_CONFIG` | absolute `.recovery-local/primary.local.json` | explicit `.recovery-local/test.local.json`; no automatic Aura fallback |
| `CIP_AUTH_CONFIG` | ignored JSON `{url, public_key}` | path must resolve inside `.recovery-local`; never a service-role key |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | optional explicit overrides | HTTPS project `.supabase.co` origin; trusted `/auth/v1/user` verification |
| `CIP_CONNECTION_TIMEOUT` | 3 seconds | positive, maximum 10 |
| `CIP_QUERY_TIMEOUT` | 10 seconds | positive, maximum 30 |
| `CIP_ENABLE_EXTERNAL_AI` | `false` | leave disabled; paid provider use needs owner authorization |
| `VITE_API_URL` | http://127.0.0.1:5000 | browser regression explicitly uses isolated 5001 |
| `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` | existing frontend configuration | public client settings; never expose a service-role key |

Backend Google sign-in uses the existing Supabase project and its actual Auth-server verification. Missing configuration fails closed for protected calls. A real Google session was not created during automated tests. Local OAuth redirect origins must already be allowed in the owner's Supabase project; no remote settings were changed.

## Regression commands

```powershell
$AppPython = Join-Path $PWD '.recovery-local\env\Scripts\python.exe'
& $AppPython -B -m recovery start --role test  # only if not already running
$env:CRIME_INTEL_RECOVERY_TEST_CONFIG = Join-Path $PWD '.recovery-local\test.local.json'
& $AppPython -B -m phase3.run_tests
& $AppPython -B -m phase3.verify_preservation

Push-Location crime-intelligence-ui
node --experimental-strip-types --test tests/*.test.ts
node node_modules/typescript/bin/tsc --noEmit
node node_modules/eslint/bin/eslint.js .
node node_modules/vite/bin/vite.js build
Pop-Location
```

Node 24.14.0 was used. Tests use built-in `node:test`; no npm dependency was added. Restore existing UI dependencies from its existing lockfile if needed. The preserved Phase 2 environment includes backend runtime/test dependencies. Add the optional free PDF extraction dependency with `.\.recovery-local\tools\uv\uv.exe pip install --python .recovery-local/env/Scripts/python.exe --require-hashes -r phase3/requirements-test.lock`. Set `UV_CACHE_DIR` and `UV_PYTHON_INSTALL_DIR` inside `.recovery-local` as the recovery bootstrap does. Phase 2 dependency locks remain unchanged.

The combined backend runner disables dotenv, strips provider settings and blocks non-loopback sockets. Six integration cases require the explicit test configuration. The outage test cleanly stops/restarts only the test role. Never run competing integration suites against that role concurrently.

For browser regression, stop a normal frontend first, then run three terminals:

```powershell
# 1. Test-only backend. Uses actual isolated test Neo4j and an in-process mocked
# trusted Auth server with random test-only HMAC signing. Never use for development.
& .\.recovery-local\env\Scripts\python.exe -B -m phase3.e2e_server
# 2. UI with test API explicitly selected.
$env:VITE_API_URL='http://127.0.0.1:5001'
Set-Location crime-intelligence-ui
node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort
# 3. Repository root, after both servers are ready and no source edits are pending.
node phase3/browser.cjs
node phase3/browser_outage.cjs
& .\.recovery-local\env\Scripts\python.exe -B -m phase3.verify_pdfs
```

Browser scripts use preinstalled Playwright and Edge. Override `PLAYWRIGHT_MODULE` with an installed module path and `BROWSER_EXECUTABLE` with an installed Chromium-family executable on another workstation. No browser package is downloaded by these scripts. All external browser requests are blocked. Test sessions, raw logs, downloads, screenshots and database files remain ignored under `.recovery-local`; sanitized JSON summaries are in `phase3/evidence`.

## Troubleshooting and recovery

- Readiness 503: inspect `checks`, run the Phase 2 read-only `verify`, check the enrolled primary and ignored instance logs. Do not run the legacy importer or replace unavailable values with zero.
- Auth 401: sign in again; the client attempts one refresh. Auth 503: verify explicit public Supabase configuration/connectivity; public historical views remain usable. Automated tests do not prove live OAuth/provider functionality.
- Optional voice/AI 503: disabled is intentional. No paid call was authorized or made.
- Port in use: stop the corresponding owned foreground server with Ctrl+C. Do not kill unrelated processes or delete database state.
- UI after editing the auth module: restart Vite before final regression; an in-flight HMR run produced a context mismatch, while clean-start verification is recorded separately.
- Missing Census populations or incompatible boundaries: expected for Telangana/Ladakh and Andhra Pradesh/Jammu & Kashmir. See CONTRACT; do not backfill them.
- Restore: use the existing logical/native backup manifests and isolated restoration procedure in `recovery/README.md`. Both archives were reverified; do not overwrite primary during ordinary app troubleshooting.

## Rollback

Stop application processes first and preserve any later owner work. The scoped Phase 2 checkpoint is `9e8699b`; Phase 3 changes are reviewable working-tree changes on `recovery/crime-intel-v2-phase3`. Review `git diff 9e8699b -- <specific-path>` and save a patch before restoring selected application files. New Phase 3 files can be moved to a separately verified archive path if rollback is needed. Do not use `git reset --hard`, `git clean`, recursive deletion, forced pushes or blanket restore. The primary data did not change and requires no database rollback.
