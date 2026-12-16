# Phase 8 — Predictive Intelligence 2.0

Verified locally on 16 December 2026, Asia/Kolkata. Full datasets, fitted JSON parameters, logs and runtime state remain ignored and owner-local. Commands: [README](README.md). Scientific release decision: [negative-result model card](MODEL_CARD.md).

## 1. Status and executive summary

**COMPLETE for the authorized local scope.** Implementation, real-data evaluation, preserved regression, browser and PDF verification are complete. The framework builds immutable research datasets, evaluates prespecified baselines/candidates chronologically, verifies JSON model artifacts, enforces explicit lifecycle/release gates and integrates read-only forecasting availability into Flask, the existing dashboard and authenticated CIO.

**No numerical forecast qualifies for application publication.** The five-year headline coverage does not form a five-year harmonized target. Exact definitions have only one to three annual periods, the 2024 transition has no holdout, and the tested ridge candidate performs worse than persistence. An unavailable result is the scientifically supported outcome; passing software tests does not establish predictive validity.

## 2. Accepted checkpoint and repository handoff

Started clean on accepted Phase 7 `b268ea1841f6c9873139e9e426d5b0b810f04d32`, parent `0b9427510a5033934bbccffde926d4f84803655d`. The local origin tracking reference matches the accepted Phase 7 hash. Created `recovery/crime-intel-v2-phase8` directly from it. No main/remote/history changes or commits were made. Recovered context from actual Phase 7/6 reports, relevant Phase 5 definitions, temporal/demographic readers, original training sources/notebook, active inference and test/browser infrastructure.

Initial primary was offline with a stale running record: the recorded PID was absent and both enrolled ports were unbound. Preserved that runtime record, marked it stopped/unclean and restarted the same identity-enrolled home using existing lifecycle tooling. The source worker also had an absent PID/stale heartbeat; restarted the existing standalone worker with its existing publication-disabled policy. No store replacement, archive restoration, task installation or second scheduler occurred.

Primary matches **4,847 nodes / 18,363 relationships**, 36 jurisdictions and 14 crime definitions. Crime revision is `ci:revision:abd53079e2a11bcf8ab5de48cdbf2f9f`; demographic revision is `ci7:revision:66803a711029a291f28f254253641bb1`. [Baseline](evidence/baseline.json).

## 3. Data feasibility and actual usable sample sizes

The dataset contains **756 registered-count cells across 14 exact definitions**, with no missing count cells. These are overlapping tasks, not 756 independent observations of one outcome. Retained total: 108 cells, 36 jurisdictions × three years (2020–2022). Five official pre-transition families: 72 cells each over 2022–2023. Seven 2024 definitions and the retained women category each have 36 cells for one period. The repeated 2022 totals/other overlaps are never pooled as additional independent training examples.

The full metric-by-definition audit includes rates, shares and chargesheet percentages, missingness, boundary qualifications, same-year population matches and exclusion reasons. [Compact matrix](FEASIBILITY.md), [machine-readable matrix](evidence/feasibility.json). No demographic projection is a crime observation. Rate forecasting is excluded for insufficient longitudinal compatible denominators, including female denominator restrictions.

## 4. Original Random Forest assessment

The protected artifact is a 100-tree, three-class RandomForestClassifier with feature order `Crime_Rate_2022`, `Women_Crimes_2022`, `Chargesheet_Rate_2022`. Existing preprocessing derives labels from same-year crime rate (weight .5), women share (.3), inverse chargesheet rate (.2), then sample-wide .33/.66 quantiles. The source dataset has 36 cleaned rows. The script uses a seeded random 80/20 stratified row split, not a chronological forecast holdout. Label construction is circular with contemporaneous predictors; quantile thresholds precede splitting.

The notebook contains different binary labels/feature definitions, an 800-tree forest, inconsistent scaler usage and final XGBoost serialization. It cannot be asserted to reproduce the retained three-class artifact. The script's output path also differs from the protected root artifact. This is engineered-label classification, not validated future crime forecasting. No classification accuracy is compared with forecast regression errors; legacy access and the 2022 contract remain unchanged. [Audit](evidence/legacy-assessment.json).

## 5. Statistical comparability

Use exact category IDs and identical within-jurisdiction boundary identities. Do not bridge retained/official 2022 observations or pre-transition/2024 definitions; even SLL follows the accepted dictionary's cross-transition qualification rather than an invented equivalence. No IPC/BNS coefficient, learned break effect or implied legal harmonization is used. Three-year retained evaluations remain explicitly repository-qualified, including uncertain geographic effective dates. Five-year arithmetic history is displayed separately without implying harmonized incidence.

The bounded historical investigation found older official editions in the [NCRB archive](https://www.ncrb.mha.gov.in/crime-in-india-all-previous-publications.html). Older tables/boundary/vintage reconciliation is a separate opportunity. No new historical data was acquired or published, and evaluation proceeded on the accepted snapshot.

## 6. Reproducible dataset construction

The builder records logical/observation identities, crime and contextual demographic revisions, source releases, target/category definitions, jurisdictions, periods, boundary IDs, missingness, cutoff and transformation version. Source markers are checked before and after explicit revision-pinned reads. Mixed revisions, duplicate keys/cells, synthetic research inputs, missing boundary IDs and invalid counts fail closed. Missing values are not zero-filled.

Canonical dataset checksum: `a2f2e3bc2648100914ce64f2da7541b6e2a80c4854d5c5de53eef22a06c32810`. Extraction timestamp is separate from deterministic content identity. Full raw observations, generated rows, features, fold membership, predictions and artifacts stay local; the [tracked manifest](evidence/dataset-manifest.json) contains metadata only.

## 7. Features and leakage controls

Use previous compatible annual count only. Ridge uses fold-local standardized `log1p(lag1)` and log target; baselines use their own training histories. No current population, same-period target-derived feature, future realized denominator, protected demographic characteristic or socioeconomic proxy is used. Feature origin and target observation identities are materialized separately; model fitting reconstructs features only from that fold's training years.

## 8. Baseline/candidate rationale

Persistence and historical mean require one training period. Drift uses the endpoint slope with at least two periods and nonnegative clipping. A single pooled Ridge candidate (alpha 10, SVD, intercept, no tuning or random seed needed) provides a transparent shrinkage comparison using already installed NumPy/sklearn. Log exponentiation is exploratory and is not claimed to estimate an unbiased conditional count mean. No seasonal, tree, Poisson, dispersion or deep-model search is justified by the tiny number of independent annual transitions. No dependency downloads, GPU, paid API or infrastructure were used.

## 9. Temporal backtesting

Expanding-window whole-year holdouts exclude every held-out jurisdiction target from training. Retained persistence/mean predict 2021 and 2022. Drift/ridge require two training periods and therefore predict only 2022. Official pre-transition persistence/mean predict 2023 from 2022; those one-period fits are identical. Other definitions have no valid holdout. There is no random row split, tuning holdout, genuine as-published vintage claim, independent-State replication claim or jurisdiction-transfer validation claim. Forecasting benchmarks/chronological evaluation follow the concepts in [Forecasting: Principles and Practice, chapter 5](https://otexts.com/fpp3/toolbox.html#time-series-cross-validation).

## 10. Actual evaluation results

Retained aggregate, common **2022** holdout, 36 State/UT cells:

| Method | MAE, cases | RMSE, cases | WAPE | Signed bias, cases |
|---|---:|---:|---:|---:|
| Persistence | 28,905.67 | 67,165.44 | 17.8646% | +7,537.89 |
| Drift | 30,879.69 | 78,567.86 | 19.0846% | −6,489.19 |
| Pooled ridge | 68,150.91 | 120,607.00 | 42.1194% | −65,804.60 |

Across both retained baseline origins (72 cells), persistence WAPE is 17.2417%, historical mean 20.6339%. Those different-origin aggregates are not the direct candidate comparison. On the single official 2023 holdout, persistence WAPE: total 8.1527%, women 5.1697%, cyber 27.8813%, IPC/BNS pre-transition aggregate 6.6673%, SLL 13.1995% (rounded here; exact results in evidence). Errors are forecasts of registered counts, not classification accuracy or actual incidence. [Per-fold/aggregate results](evidence/experiments.json); full per-jurisdiction errors/predictions remain local.

## 11. Baseline-relative performance and failure cases

On identical 2022 cells, drift WAPE is **6.83% worse** and ridge **135.77% worse** than persistence. Ridge macro jurisdiction WAPE is 50.53%, national WAPE 40.67%; national sum agreement does not establish local accuracy. Pandemic-era declines and heterogeneous State scales undermine the pooled relationship. MASE uses training-only jurisdiction differences; undefined/zero denominators are excluded with defined-sample counts. No zero-target MAPE or invented accuracy percentage is used. Per-State errors and largest-error cases are retained in owner-local `experiment.json`.

## 12. Eligibility decisions

Prespecified release policy: at least eight comparable periods, five annual origins, complete 36-jurisdiction coverage, qualified compatible definitions, latest accepted period, stable errors, calibrated uncertainty and baseline-relative evidence. These are conservative controls, not a theorem of sufficiency. **40 fitted method/definition combinations; 14 with held-out evaluations; zero eligible or approved models.** Earlier development manifest iterations remain retained/retired locally (114 retained manifests total; 40 current candidates). All current models are evaluated candidates; training completion never means approval. Explicit approval recalculates eligibility and refuses unsupported release.

## 13. Actual forecasts

**None published.** The API identifies last observed year 2024, origin 2024, next target reporting period **2025**, horizon one, and null point estimate. It does not relabel this as a live 2026 estimate, recursively extrapolate to 2036, add predictions to official graph totals or produce partial national sums. Eligible national retrieval would require exactly all 36 same-period jurisdiction outputs and use their sum without arbitrary scaling.

## 14. Uncertainty

No calibrated interval or confidence score is produced. At most two dependent annual error origins cannot support reliable calibration or coverage validation. Thirty-six correlated jurisdiction residuals are not independent temporal calibration years. Error stability and interval validation remain false; approving a future model would require reviewed evidence and a corresponding statistical protocol, not merely adding years or clicking approve.

## 15. Registry and reproducibility

Immutable parameter JSON artifacts include canonical identity/checksum, dataset checksum, crime/demographic revisions, transformation/model version, target, cutoff, feature schema, dependency versions, prespecified parameters, evaluation/release decision, timestamp and limitations. Dataset/model corruption fails verification. Original pickle remains untouched. Explicit evaluated/approved/rejected/retired states, clearing selection and rollback preserve historical files; only previously approved/currently eligible models can be reselected. New crime revisions/changed feature transformations require reevaluation. Demographic changes matter when used as features; these count-only models record demographic context without falsely requiring live population. No automatic retraining/promotion is installed.

## 16. Application, CIO and PDFs

Flask adds bounded read-only target/availability endpoints using existing temporal readers; requests never train. The existing dashboard receives one functional evidence panel, without new navigation/framework/redesign. It distinguishes observed counts, definition changes, model results, evaluation errors across all 36 jurisdictions and empty/error states. Legacy experimental access remains separately labeled.

CIO handles forecast intent before historical retrieval/optional provider calls, retrieves verified eligible outputs only and refuses unsupported horizons, rates, individual criminality and enforcement recommendations. Protected endpoints, conversation isolation and optional-provider controls are preserved. Existing historical PDF generation is unchanged and contains no forecasts; three actual exports are checked against selected-year APIs, every State row, annual history and provenance.

## 17. Performance

Real extraction: 0.289 s; all candidate evaluation: 0.064 s. Current JSON artifacts total 343,720 bytes; exact per-method durations and current identities are in experiment evidence. Candidate inference median 0.066 ms across 40 fitted artifacts, without publishing those outputs. Three live availability reads under concurrent verification: median 550.4 ms, payload 4,833 bytes. These are local measurements, not production SLA claims. Per-candidate final fitting durations are recorded; no broad hyperparameter grid or background training exists. [Measurements](evidence/performance.json).

## 18. Regression and browser verification

Final validation: **297 distinct backend tests**, **13 frontend tests**, **46 browser checks** (22 preserved Phase 5 + 7 Phase 6 + 10 Phase 7 + 7 new), and **three freshly exported PDFs** passed. National, Delhi and comparison PDF totals, every State row, annual history and source checksums match the selected 2024 API. [Unique validation summary](evidence/test-summary.json), [PDF proof](evidence/pdf-tests.json). The full backend run passed 296/296 (zero failures/skips); a final focused run passed 20/20 after correcting descriptive baseline feature metadata and ensuring retired history does not consume the active-registry read budget. The union is 297 distinct backend tests (267 preserved + 30 new), not 316 summed passes. Numerical model calculations/results were unchanged by those final metadata/budget changes. Frontend: 13/13 tests, TypeScript/format/production build pass; zero lint errors and 29 preexisting warnings. Preserved Phase 6 browser: 7/7, Phase 7: 10/10; new Phase 8: 7/7. One early Phase 6 run preceded backend readiness; rerun passed. The first new browser run exposed a test navigation race after the existing full-page year reload; awaiting that reload fixed the test. No application assertion was relaxed.

New browser eligible-output values are explicitly intercepted UI-only fixtures and excluded from scientific experiments. Synthetic data is used only for deterministic software tests. Unique counts are derived from pytest node IDs; passing focused reruns supersede only the same affected tests.

## 19. Preservation and security

All six original checksums and 29 protected archive checksums/sizes match at both baseline and handoff. The complete primary graph content fingerprint is unchanged, including original States, accepted crime/demographic observations and relationships. [Final preservation](evidence/preservation.json), [handoff](evidence/handoff.json). Crime totals remain 6,601,285 (2020), 6,096,310 (2021), 5,824,946 (2022), 6,241,569 (2023), 5,885,867 (2024); 2024 women 441,534 and cyber 101,928. No graph migration occurred. CADE runs in source-checking mode, publication/maintenance disabled. Proposed files pass configured-value/key/token scanning; source reproductions, fitted datasets, local configs, logs/builds/credentials remain ignored. No unrelated owner changes existed at start; all edits remain unstaged/uncommitted.

## 20. Scientific limitations and threats

Short histories, pandemic shocks, statutory transition, changing registration behavior, underreporting, jurisdiction differences, corrected historical vintages, uncertain geographic effective dates and correlated State errors limit interpretation. Population projection uncertainty would additionally matter if scenario features were introduced; none are used here. No causal conclusions, inherent-danger rankings, individual risk scores, automated policing advice, academic novelty or production-readiness claims are made. Existing research artifacts are owner-local while redistribution permissions remain unresolved. Model loading trusts owner-generated files only; checksums do not authenticate arbitrary external artifacts.

## 21. Startup, evaluation and rollback

Use [README commands](README.md) and existing Phase 7 application startup. Primary, backend, frontend and source-checking worker are left available after verification; isolated test homes are cleanly stopped. `phase8 backtest` explicitly reproduces research; `phase8 verify` checks its artifacts; `phase8 rollback` clears selection while retaining history. No graph restore is needed for this read-only phase. Accepted Phase 7 native restoration/logical reconstruction proofs are reused because their code, graph and inputs are unchanged. No unnecessary new full reconstruction, backup archive or paid deployment was performed.

## 22. Recommended exact Phase 9 boundary

Start only with separate owner authorization and its own brief. Preserve the read-only model contract and unavailable result. A useful evidence prerequisite is a bounded, separately reviewed acquisition of compatible older NCRB definitions/boundaries and as-published vintages, followed by more annual origins, stability/calibration review and controlled reevaluation. This is a recommendation, not Phase 9 implementation or approval of a forecasting release.

All Phase 8 changes remain uncommitted for owner review. No push, deployment, automatic publication/promotion, scheduler installation, history rewrite or later-phase implementation occurred.
