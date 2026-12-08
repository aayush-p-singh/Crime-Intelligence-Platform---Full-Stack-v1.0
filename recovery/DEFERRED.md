# Phase 3 and later register

No listed application feature is silently changed in Phase 2.

| Priority | Item | Required evidence / future acceptance |
|---|---|---|
| High | /map-data returns only name/risk; dashboard generates substitute statistics | Return real source metrics; forecasts/PDF must not present generated statistics as evidence; preserve visual identity |
| High | Removed Neo4jConnection.get_state_data | Restore tested reader contract without changing graph meaning |
| High | Flask API does not enforce Supabase authentication | Validate identity/authorization at API, including paid AI endpoints |
| High | Different model/formula risk methodologies and missing riskLevel | Define distinct versioned semantics; do not copy a label arbitrarily |
| Medium | National KPI arithmetic averages | Distinguish unweighted jurisdiction means from official national rates |
| Medium | Comparison ordering and API TypeScript payload mismatches | Match selected state identities explicitly and validate actual payloads |
| Medium | CIO memory helper not integrated | Isolated per-user conversation history with regression tests |
| Medium | Source attribution is not claim verification | Evaluate generated claims against retrieved evidence |
| Medium | DB lifecycle, app startup failure handling and timeouts | Health/readiness and bounded graceful degradation |
| Medium | Voice upload controls, request timeouts and temp-file cleanup | Provider-mocked tests; validate audio behavior without unauthorized credits |
| Medium | Tracked historical .venv and unpinned original requirements | Separate approved Git-index cleanup; never remove during Phase 2 |
| Low | joblib emits NumPy 2.5 shape-assignment deprecation | Preserve model; evaluate compatible joblib maintenance separately |
| Future | Temporal graph, latest NCRB, automated ingestion, population estimates, revisions | Versioned reference periods, geographic boundaries, source releases and official/provisional/estimated classifications |
| Future | Model training/validation and research claims | Auditable model/data versions; no recovery-phase retraining |
| Future | Production security, monitoring, public deployment | Separate approval and operational budget |

## Future compatibility note — documentation only

Candidate entities: Jurisdiction/State, CrimeStatistics, CrimeCategory, PopulationEstimate, SourceRelease, ProjectionModel, DatasetRevision. Distinguish publication time, observation period, boundary version, revisions and estimates. Preserve State.name lookups through a versioned API adapter during migration. Phase 2 provenance, reference-year/unit fields, deterministic identities and source hashes provide lineage for that later migration; none of those future nodes/relationships are created now.
