export interface ForecastAvailability {
  availability: "available" | "unavailable";
  targetMetric: string;
  geographicScope: string;
  lastObservedYear: number;
  targetPeriod: number;
  forecastHorizon: number;
  pointEstimate: number | null;
  modelId: string | null;
  method: string | null;
  trainingCutoff: number | null;
  crimeRevisionId: string;
  evaluationStatus: string;
  uncertainty: { available: boolean; reason?: string };
  reasons: string[];
  limitations: string[];
  historicalCoverage: {
    year: number;
    value: number | null;
    categoryId: string | null;
    comparability: string;
  }[];
  baselineComparison: {
    method: string;
    categoryId: string;
    trainingCutoff: number;
    temporalOrigins: number;
    metrics: { mae: number; wape: number | null } | null;
    baselineRelativeWapeImprovement: number | null;
    eligible: boolean;
  }[];
}

export function forecastLabel(result: ForecastAvailability): string {
  return result.availability === "available" && result.pointEstimate !== null
    ? `${result.pointEstimate.toLocaleString("en-IN", { maximumFractionDigits: 0 })} model forecast`
    : "No eligible forecast";
}
