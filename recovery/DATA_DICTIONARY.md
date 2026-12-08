# Historical recovery data dictionary

Scope: 36 retained jurisdictions, 2020–2022. Source status is **retained repository evidence**, not independent certification of official NCRB/Census publications. Exact lineage and hashes are in artifacts/source-provenance.json and original-checksums.json. Original download URLs/table IDs are unknown.

The authoritative recovery input is artifacts/historical-recovery.json: format_version, dataset_id, source hashes, records, and a canonical content_sha256. JSON excludes nonfinite numbers. Missing numeric graph properties are omitted, never replaced with zero. Each graph node additionally stores recoveryContentSha256.

| Property | Type / unit | Definition / availability |
|---|---|---|
| name | string | Lowercase canonical legacy lookup identifier; unique |
| recoveryId | string | Stable namespace + hash of canonical name; deterministic |
| crime2020 / crime2021 / crime2022 | integer, reported cases | Retained IPC+SLL annual totals |
| totalCrime | integer, cases | Approved compatibility alias of crime2022; not proof of deleted database contents |
| population2022 | float, **lakh** | Retained NCRB-table projected population; original legacy unit unchanged |
| population2022Persons | integer, persons | Explicitly named conversion of projection × 100000, preserving source rounding |
| crimeRate | float, cases per lakh | Retained published 2022 rate; not recomputed using Census 2011 |
| chargesheetRate | float, percent | Retained 2022 IPC+SLL chargesheet rate |
| womenCrime | integer, reported cases | Retained raw 2022 crimes against women |
| womenCrimePercent | float, percent | womenCrime / crime2022 × 100; ratio of these retained counts, not a population rate |
| population2011 | integer, persons | Census 2011 State/Total record; omitted for Telangana/Ladakh. Andhra Pradesh/J&K carry explicit boundary mismatch flags. Merged UT equals the two retained Census totals summed |
| crimePer100k | float, cases per 100000 persons | Derived using 2011 denominator; unavailable for Telangana/Ladakh and suppressed for incompatible Andhra Pradesh/J&K boundaries. Never describes current estimated population |
| legacyRiskLabel | string | Preserved processed Risk_Level, **unvalidated legacy metadata**, not a validated prediction |
| legacyRiskScore | float | Existing processed score only; missing scores remain omitted; no reconstruction/imputation |
| riskLevel | **absent** | No arbitrary risk methodology selected; reader remains unsatisfied until Phase 3 |
| crimeReferenceYears | integer list | [2020, 2021, 2022] |
| crimeRateReferenceYear / womenCrimeReferenceYear | integer | 2022 |
| population2022ReferenceYear / population2011ReferenceYear | integer | 2022 / 2011; year metadata does not imply value availability |
| population2022Unit | string | lakh |
| sourceVerification | string | retained-repository-only-not-independently-certified |
| recoveryDataset / recoveryContentSha256 | string | Managed baseline identity and content fingerprint |
| dataQuality | string list | Explicit source, legacy-risk, boundary and recovered-value limitations |
| unavailableProperties | string list | Absent numeric properties and deliberately absent riskLevel |

No State relationships are reconstructed. No current population estimate, temporal schema, embeddings or new crime years are introduced.

Corrections: source-backed womenCrime values 178 and 126 and their same-year percentages; suppress two boundary-incompatible crimePer100k values. Original retained data remains byte-identical. Missing Risk_Score is not filled, and existing High labels for missing-score rows are preserved only as legacy metadata.

## Reader compatibility

Satisfied at the data level: State names, three annual counts, totalCrime alias, crimeRate, womenCrime, chargesheetRate, legacy population units. Database counts are integers; consumers' existing float/int conversions remain applicable.

Intentionally unsatisfied: s.riskLevel; crimePer100k for four jurisdictions lacking a usable boundary-compatible denominator; population2011 for two jurisdictions. The removed Neo4jConnection.get_state_data method and /map-data payload are application defects; this phase does not repair them.
