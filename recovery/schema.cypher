// Applied by the safe loader only after target identity and data validation.
CREATE CONSTRAINT crime_intel_recovery_state_name IF NOT EXISTS
FOR (s:State) REQUIRE s.name IS UNIQUE;
// No relationship types, riskLevel values, vectors or temporal nodes are introduced.
