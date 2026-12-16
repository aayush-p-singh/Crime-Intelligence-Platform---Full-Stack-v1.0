# Phase 8: aggregate forecasting research

Run from the repository root with `.recovery-local/env/Scripts/python.exe -B -m phase8 <command>`. No command writes crime/demographic graph data, starts a scheduler, or enables automatic training/promotion. Source-checking CADE remains independent.

| Command | Purpose |
|---|---|
| `inspect` | Read accepted revisions and feasibility matrix |
| `dataset --cutoff 2024` | Freeze deterministic research dataset, raw snapshot and lag feature identities |
| `baselines` | Evaluate persistence, historical mean and drift |
| `candidates` | Evaluate the prespecified pooled ridge candidate |
| `backtest` | Evaluate the complete small candidate set and register JSON artifacts |
| `registry` | Inspect immutable model identities and lifecycle state |
| `forecast --target cyber --scope delhi --year 2025` | Retrieve an approved eligible next-period forecast, or explicit unavailable result |
| `verify` | Verify model manifests, parameters and original training dataset checksums |
| `approve --model <64-character ID>` | Explicit approval; refuses ineligible/stale artifacts |
| `reject --model <ID>` / `retire --model <ID>` | Remove selection while retaining historical artifacts |
| `rollback --model <ID>` | Reselect a previously approved, currently eligible model |
| `rollback` | Clear all model selections without deleting research history |

All currently evaluated models are **ineligible**. Approval cannot override the scientific gates. Eight comparable annual periods and five origins are conservative prespecified release floors, not universal sufficiency guarantees. Error stability and calibrated uncertainty must also be established. Those conditions are intentionally not asserted from these short sequences. More data alone does not automatically enable release; the statistical protocol must be reevaluated explicitly.

## Reproduction and storage

Use the accepted Phase 7 Python/Neo4j installation and startup instructions. Backend/frontend startup remains `phase3/start.ps1 -Component Backend|Frontend`. The backend imports Phase 8 read-only services; it never trains on dashboard access. No new dependencies, GPU, paid service or deployment are required.

`.recovery-local/phase8/` stores full raw snapshots, immutable `datasets/<checksum>.json`, separately materialized lag identities under `features/`, training/validation year membership under `folds.json`, held-out predictions, full jurisdiction error reports, JSON model artifacts and the registry. Government reproductions remain ignored and owner-local. Git-suitable evidence contains definitions, hashes, sample counts, aggregate error metrics and national fold summaries, not full source tables. Do not copy the ignored artifacts to a public repository without resolving source permissions.

Canonical dataset hashes include exact observation identities, source releases, definitions, jurisdictions, periods, boundary identities, cutoff, features, missingness and transformation version. The extraction timestamp is recorded separately so identical data hashes remain deterministic. Crime and demographic markers are read before extraction and checked again after; every observation is explicitly crime-revision pinned. Demographic revisions are context only: no population feature is used. Repeated 2022 values under different definitions are separate tasks, never independent examples pooled together.

Models use JSON parameters and checked canonical manifest hashes. No new pickle/joblib load boundary exists. Only the protected original classifier uses its established checksum-pinned legacy loader. Keep all new artifacts under the owner-controlled ignored workspace; checksums establish integrity, not authorship of arbitrary external files.

The training script records source/dependency identities and deterministic parameters. Scalers see training lag pairs only; all 36 held-out-year targets remain excluded. Optional `--cutoff` must identify an observed period. Full held-out predictions stay local; sanitized results are `evidence/experiments.json`. Changing accepted crime revision, feature transformation or model version requires reevaluation; a changed demographic revision matters when demographic features are actually enabled. Automatic retraining and promotion remain disabled. Retained historical artifacts continue to verify against their original datasets.

## API, UI and responsible use

`GET /api/forecasts/targets` lists aggregate targets and disabled automation. `GET /api/forecasts/availability?target=total|women|cyber|ipc-bns|sll&scope=national|<canonical jurisdiction>&targetYear=2025` returns results, historical coverage, model/evaluation identities, baseline comparisons, limitations and availability. Unsupported parameters, scopes and horizons fail explicitly; artifact corruption or database failure returns sanitized errors. This public read boundary follows existing public historical statistics. Existing protected model/CIO endpoints retain authentication.

With observed crime through 2024, the next reporting period is 2025 even when the calendar is 2026. The historical reporting-year selector does not alter that horizon. National forecasts, if ever eligible, require exactly all 36 unique jurisdictions and sum their same-period compatible forecasts; no partial national sum or arbitrary reconciliation is allowed. Uncertainty is unavailable now, not a fabricated confidence score. No model output enters official crime totals, population projections, graph observations or PDF historical exports.

The dashboard adds one functional panel preserving its existing layout and visual language. It lists historical counts by definition without a connecting cross-transition line and explains unavailable forecasts. The legacy classifier remains separate and explicitly experimental. CIO intercepts forecasting intent before historical lookup/LLM explanation, retrieves only approved outputs and declines unsupported future, rate, individual-risk and enforcement requests. Conversation authentication/isolation are unchanged.

## Validation and rollback

Start the existing isolated `test`, `temporal-test`, `cade-test` roles through `recovery.local_neo4j`; mutation tests must never target primary. Run `python -B -m phase8.run_tests phase8/tests` while developing, then `python -B -m phase8.run_tests` once stable. This runner preserves all previous suites, blocks external sockets and dotenv, and writes Phase 8 evidence only.

Use existing frontend TypeScript, Prettier, ESLint, Node tests and Vite build. Run `phase6/browser.cjs`, `phase7/browser.cjs` against normal primary and `phase5/browser.cjs` against its documented isolated 5001 server/frontend configuration; then run `phase8/browser.cjs` against primary. Browser fixtures for eligible output are explicitly UI-only; they are not research observations. Reuse the preserved PDF numerical checker on three newly downloaded reports.

Immediate model rollback is `phase8 rollback`; this removes selection and preserves all artifacts. Historical/API/population behavior remains intact when forecasts are unavailable. No graph migration occurred, so the accepted Phase 7 native restoration/logical reconstruction evidence remains applicable. Application rollback should preserve owner work and restart the accepted application in an isolated checkout if needed; do not hard-reset, delete archives or rewrite history.
