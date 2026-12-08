# Phase 3 application contract

This contract describes the active Flask application and React consumers. The historical Flask templates are retained source but are not the restored React user interface. Exact methods, handler names and access policy are generated from Flask in [evidence/endpoints.json](evidence/endpoints.json). No production configuration or database is used.

## Architecture and configuration

`ApplicationConfig` selects an explicit enrolled recovery JSON. `Neo4jConnection` owns one lazy, fork-aware, locked driver pool per process (four connections, 200-second lifetime, 3-second transient retry budget, 5-second acquisition timeout). Every session names `neo4j`; the enrolled role, database ID, Community edition and exact server version are checked. Only two fixed, read-only Cypher patterns are accepted: all State properties ordered by name and persisted relationship count. No user text is interpolated into Cypher. State aliases are normalized against the recovered 36-name allowlist. `get_state_data` delegates to the shared reader.

`AnalyticsService` is authoritative for serialization, missing values, annual totals, comparisons, growth, compatible rates, graph representation and report packets. `LegacyModel` owns hash/version-gated inference. Dashboard, map, CIO and PDFs use this layer rather than separate numerical methods. Application startup is lazy; a database failure produces stable 503 responses. Drivers close at exit and invalidated connections are discarded after a read failure.

`development` accepts only the enrolled primary role. `test` accepts only the enrolled test role. Other environments refuse database access during this phase. Tests may inject an auth/provider/database boundary only in `test`; no development bypass exists. The original backend `.env`, old Aura configuration and tracked legacy environment are not loaded or altered.

## Endpoint inventory and consumer policy

All responses are JSON except voice audio. GET endpoints use public, aggregate historical data unless explicitly protected below. Public legacy classifications are intentionally available alongside public historical statistics: local deterministic inference, no user history, no paid provider, no privileged action. Custom-feature POST classification is bounded and rate-limited by remote address. Protected resource access is rate-limited by authenticated subject. This is a local restoration policy, not production hardening.

| Route | Method / inputs | Main response and consumer | Access / dependency |
|---|---|---|---|
| `/health/live` | GET | `status: alive`; process only | Public; no database |
| `/health/ready` | GET | `checks.database/model/assets`, status; home status | Public; real enrolled DB, six hashes, unique constraint, model |
| `/states` | GET | sorted canonical string names; selectors | Public; DB |
| `/map-data` | GET | 36 State records plus `prediction`, experimental `risk` compatibility alias; dashboard/map | Public; DB; model failure becomes explicit unavailable classification |
| `/state/<state_name>`, `/api/state/<state_name>` | GET; canonical name or recovered alias | shared State record; adapters/detail | Public; DB |
| `/compare/<state1>/<state2>` | GET; distinct valid names | exactly two records in requested order, with experimental classifications; comparison | Public; DB |
| `/api/dashboard/kpis` | GET | national aggregation, coverage and limitations; home | Public; DB |
| `/api/dashboard/trend` | GET | actual 2020, 2021, 2022 national counts | Public; DB |
| `/api/dashboard/{crime-rate,women-crime,chargesheet,total-crime}` | GET | top ten supported state metrics, deterministic descending value/name ordering | Public; DB |
| `/api/charts/{crime-rate,women-crime,chargesheet,total-crime}` | GET | same metric contract, all 36 valid jurisdictions | Public; DB |
| `/api/dashboard/risk-distribution`, `/api/charts/risk-distribution` | GET | counts of actual experimental model classes, explicit kind | Public; DB/model; failure 503 |
| `/api/predict/<state>` | GET | legacy classification, real classifier probabilities and limitations; dashboard | Public; DB/model |
| `/api/forecast` | POST; exact three historical features, optional `referenceYear:2022` | legacy experimental classification; old `forecasted_threat_level` alias explicitly disclaims forecasting | Public, bounded custom inference; model; no DB/provider |
| `/predict` | POST; `{stateData:{name}}` | authoritative stored-state classification, `Risk_Level` compatibility | Protected; client numeric overrides ignored; DB/model |
| `/api/graph/<state>` | GET | actual selected State node, empty `links`, zero persisted relationship count and notice; graph page | Public; DB; unexpected relationships fail closed |
| `/api/report` | GET; omit `states` for national, or pipe-delimited one/two names | versioned historical report packet; dashboard/state/comparison PDF | Public; DB; no successful substitute on outage |
| `/api/executive-briefing` | GET | historical deterministic overview, unavailable current categories, `sources:[]`; executive card | Public; DB; no news/provider call |
| `/api/threat-intelligence`, `/api/threat-intelligence/<state>` | GET | actual historical statistics; all current threat/category scores null; map | Public; DB; optional legacy classification separately labeled |
| `/api/officer` | POST; `{message,conversationId}`; 1-2000 chars, canonical UUID | historical reply/context/evidence/retrieval limitations; CIO | Protected; DB except unavailable-current/category route; optional explanation disabled |
| `/api/insight/<state>/<metric>` | GET; allowlisted metric | 2022 stored metric, explicit unit/source contract | Protected; DB |
| `/api/voice/transcribe` | POST multipart `audio`, supported audio types, total request <=8 MiB | transcript or truthful 503; CIO | Protected; provider disabled by default |
| `/api/voice/synthesize` | POST JSON `text`, 1-2000 chars | WAV or truthful 503; CIO | Protected; provider disabled by default |

Flask also supplies automatic HEAD/OPTIONS. Invalid JSON/metric/state/scope/model input returns 400 or 404; unsupported HTTP methods use sanitized HTTP errors. Database/provider/auth availability errors return 503, missing/invalid/expired auth 401, forbidden identity 403, resource limit 429. Every response has request ID; protected responses use `Cache-Control:no-store`.

Error shape: `{error:{code,message},message,requestId}`. Messages never include stack traces, local paths, tokens, passwords or Cypher. Unexpected errors log exception type and request ID, not user messages or credentials. Flask development access logs contain route/status only. Authentication and optional AI do not prevent public historical browsing.

## Metric dictionary and reconciliation

Reference scope is 36 jurisdictions, 28 states and eight union territories. There is no national/subtotal row. A number is valid only when finite and correctly typed; missing/nonfinite values serialize as null. A genuine source zero remains zero. Count completeness propagates: a missing member makes that aggregate null; per-field coverage remains available. Missing jurisdictions cause 503 rather than a misleading complete national aggregate.

| Field | Definition / source | Year / unit | Availability and qualification |
|---|---|---|---|
| `crime2020`, `crime2021`, `crime2022` | recovered IPC+SLL registered counts | corresponding year; cases | all 36; not actual unreported crime incidence |
| `totalCrime` | exact alias of `crime2022` | 2022; cases | no sum of years disguised as annual total |
| `womenCrime` | reconciled recovered crimes-against-women count | 2022; reported cases | all 36; overlaps aggregate crimes, never added to IPC+SLL total |
| `crimeRate` | retained source-published rate, not recalculated with Census 2011 | 2022; registered cases per lakh persons | all 36; source table/denominator provenance remains uncertified |
| `chargesheetRate` | retained source-published percentage | 2022; percent | all 36; denominator not recovered sufficiently for national weighting |
| `population2022` | retained projected population | 2022; lakh | all 36; population estimates, not live population |
| `population2022Persons` | `population2022 * 100000` | 2022; persons | explicit conversion; no lakh/person confusion |
| `population2011` | recovered Census total population | 2011; persons | missing Telangana/Ladakh; incompatible old boundaries AP/J&K |
| `crimePer100k` | would require same-year compatible persons denominator | null | retained 2011/2022 mixed-year calculation is never presented as a valid rate |
| `legacyCensusCrimeRate` | qualified retained legacy mixed-year calculation | legacy only | boundary-compatible records only; diagnostic field, not used in UI/PDF/CIO |
| `yearOverYear` | `(current-previous)/previous * 100` | explicit 2020->2021 and 2021->2022 | null for missing/zero baseline; no invented history |
| `combinedHistoricalCrime` | sum of all three complete annual counts | 2020-2022; cases | explicitly multi-year |
| `derivedCrimeRate` | sum2022 cases / sum2022 projected persons *100000 | 2022; per 100000 projected persons | scope-specific compatible aggregate; not independently certified/source-published rate |
| `averageCrimeRate`, `averageChargesheetRate` | unsupported unweighted national averages | null | reasons returned; never average state percentages for national KPI |
| `risk`, `riskLevel` | API compatibility aliases of real retained model classification only where explicitly attached | legacy experimental 2022 features | never written to recovered DB; availability distinct from descriptive data |
| `riskScore`, `predictedTotalCrime`, `threatScore`, category scores | unsupported current/predictive metrics | null | no formulas or defaults synthesize them |

Verified database annual totals: **6,601,285 (2020), 6,096,310 (2021), 5,824,946 (2022)**. Combined **18,522,541**; women-crime count **445,256**, including raw-source recovery of 178 A&N and 126 merged-UT cases. Projected 2022 national rate is about **422.18 per 100,000**; exact denominator/formula are in [evidence/reconciliation.json](evidence/reconciliation.json). Repository reconciliation does not independently certify government source accuracy. Original table URLs/identifiers are unavailable and never invented.

## Authentication and conversation security

The browser attaches Supabase bearer tokens only to protected calls, never cookies, and retries once after a 401 refresh. Persistent failure requests the existing login screen and stores an allowlisted return route. Missing frontend auth configuration allows public pages to load and prevents sign-in/protected use gracefully.

The server validates token structure, algorithm allowlist, finite expiry/not-before, canonical UUID subject, authenticated role, issuer and audience, then calls **only the explicitly configured Supabase project's `/auth/v1/user` endpoint** over HTTPS with redirect disabled and bounded timeouts. Authorization requires its trusted signature verification and matching returned user ID. Unverified claim parsing is not accepted as identity. Anonymous/service-role tokens are rejected. No signing secret or service-role credential is exposed to the browser.

This verification supports the existing project's signing mechanism through Supabase Auth rather than assuming a particular JWKS algorithm. Sources: [Supabase getUser](https://supabase.com/docs/reference/python/auth-getuser), [JWT verification guidance](https://supabase.com/docs/guides/auth/jwts). Automated tests inject a trusted boundary that actually verifies random test HMAC signatures; it cannot be injected into a development app.

CIO memory keys are `(verified user ID, conversation UUID)`, chronological 20-message deque, 30-minute idle TTL, maximum 200 sessions. Per-conversation locking preserves order. Clear Buffer/user change creates a fresh UUID. Optional prompt context contains at most eight prior bounded messages and bounded structured evidence. User IDs and generated Cypher from clients never authorize queries. Memory is process-local and intentionally not persistent; distributed conversation persistence is deferred.

## Model and provider boundaries

Original trusted Random Forest bytes and feature order remain unchanged: `Crime_Rate_2022`, `Women_Crimes_2022`, `Chargesheet_Rate_2022`. Inputs require finite nonnegative values, integral women count, percentage <=100 and 2022 reference year. Exact sklearn 1.9.0 and original SHA256 are checked before lazy loading. Inference uses the named DataFrame columns; probabilities come from actual `predict_proba`, not a confidence heuristic. Andhra Pradesh/Delhi return High; Nagaland Low. These are compatibility checks, **not predictive validation**. No preprocessing/retraining/temporal holdout or individual criminality model was added.

No paid call was made. Default CIO uses deterministic historical intent routing; current/new-year/category requests explicitly decline unsupported information. Sarvam explanations, if later owner-authorized, remain separate unverified model-generated text; failures produce 503. Gnani voice is authenticated, disabled by default, time-bounded and cleans temporary files. Live provider success and Google OAuth sign-in remain unverified here; mocked failures establish only error behavior.

## Graph, PDF and fabricated-statistics register

| Previous behavior | Restored behavior |
|---|---|
| Dashboard generated crime totals/categories/forecasts and arbitrary rate averages | shared complete historical sums, compatible derived rate, null unsupported averages |
| Home hardcoded record/prediction counts and latency/integrity claims | actual multi-year count/36 coverage, unavailable live statistics/validated accuracy, real readiness |
| Fabricated yearly/categorical charts | actual three-year historical counts; unsupported categories disabled/unavailable |
| Comparison normalized risk/radar scores and local thresholds | deterministic requested order; stored metrics and historical count lines; experimental model labels |
| Synthetic threat/category/confidence/recommendation formulas | removed from threat service; null scores, no invented current threat or source URLs |
| Inconsistent prediction methods / arbitrary future counts | one unchanged model wrapper; exact input validation and experimental limitations |
| Graph metric/AI nodes with invented links | actual selected stored State node; zero links and explicit zero-relationships notice |
| Client-supplied identity / unprotected private AI routes | trusted server verification, bounded authenticated requests, isolated conversations |
| Client-generated PDF numbers and forecasts | fresh shared report packet, truthful scope/units/history/limitations; failure blocks export |
| Executive live/RSS/source-status implication | deterministic historical summary, sources empty, generation time distinct from reference period |
| Remote district-first map geography and fuzzy state matches | cached original state geometry only, exact normalized jurisdiction match, all 36 browser-tested |

The normal application imports no live RSS/retrieval/briefing synthesis pipeline. Existing executive-analysis modules and their ten regression tests remain intact as historical code; they are not evidence of current live-provider availability. Decorative random typing/particles remain visual animation only; they do not generate analytical values.

PDF packets include reference years, national/state/comparison scope, generation timestamp, recovered-source lineage, projected population units, compatible derived metrics and explicit limitations. No model probabilities or labels are disguised as certified risk. National/state/comparison browser downloads are checked using pypdf against every packet count and annual total, and all pages are rendered and visually reviewed. Raw PDFs/screenshots are ignored local evidence; sanitized results are tracked.
