import { supabase } from "./supabase";
import { createApiClient, isStatisticalEndpoint } from "./http";
import type { ForecastAvailability } from "./forecast";

const API_BASE_URL =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.PROD ? "https://crime-intelligence.onrender.com" : "http://127.0.0.1:5000");
const transport = createApiClient(API_BASE_URL, {
  token: async () =>
    supabase ? ((await supabase.auth.getSession()).data.session?.access_token ?? null) : null,
  refresh: async () =>
    supabase ? ((await supabase.auth.refreshSession()).data.session?.access_token ?? null) : null,
  expired: () => {
    if (typeof window !== "undefined") window.dispatchEvent(new Event("crime-intel:auth-required"));
  },
});

function request<T>(
  endpoint: string,
  options: RequestInit = {},
  protectedRoute = false,
  binary = false,
): Promise<T> {
  const statistical = isStatisticalEndpoint(endpoint);
  const year = typeof window !== "undefined" ? localStorage.getItem("crime-intel:year") : null;
  const selected =
    statistical && year && /^\d{4}$/.test(year)
      ? `${endpoint}${endpoint.includes("?") ? "&" : "?"}year=${year}`
      : endpoint;
  return transport<T>(selected, options, protectedRoute, binary);
}

export interface ChartDataPoint {
  name: string;
  value: number | null;
  year?: number;
}
export interface DashboardKPIs {
  totalCrime: number | null;
  totalWomenCrime: number | null;
  combinedHistoricalCrime: number | null;
  derivedCrimeRate: number | null;
  averageCrimeRate: null;
  averageChargesheetRate: null;
  population2022Persons: number | null;
  referenceYear: number;
  history: ChartDataPoint[];
  coverage: { jurisdictions: number; expected: number; complete: boolean };
}
export interface PredictionResult {
  name?: string;
  risk: string | null;
  riskLevel: string | null;
  status: string;
  classificationKind: string;
  modelProbability: number;
  modelProbabilities: Record<string, number>;
  limitation: string;
  referenceYear: number;
  riskScore: null;
  predictedTotalCrime: null;
}
export interface StateData {
  populationPersons?: number | null;
  populationOriginalValue?: number | null;
  populationReferenceYear?: number;
  cyberCrime?: number | null;
  name: string;
  crimeRate: number | null;
  womenCrime: number | null;
  chargesheetRate: number | null;
  totalCrime: number | null;
  crime2020: number | null;
  crime2021: number | null;
  crime2022: number | null;
  population2022: number | null;
  population2022Persons: number | null;
  population2011: number | null;
  crimePer100k: null;
  risk?: string | null;
  prediction?: PredictionResult;
  referenceYear: number;
  source: string;
  quality: string[];
  history: ChartDataPoint[];
}
export interface GraphNode {
  id: string;
  label: string;
  type: string;
  group?: string;
  [key: string]: any;
}
export interface GraphLink {
  source: string;
  target: string;
  type: string;
}
export interface KnowledgeGraphData {
  nodes: GraphNode[];
  links: GraphLink[];
  notice: string;
  persistedRelationshipCount: number;
}
export type ComparisonData = StateData[];
export type ThreatFilter =
  | "overallThreat"
  | "cybercrime"
  | "womenSafety"
  | "financialFraud"
  | "organizedCrime"
  | "propertyCrime"
  | "violentCrime"
  | "emergingCrimes";
export interface RetrievedSource {
  title: string;
  url: string;
  publicationDate?: string | null;
  summary?: string;
  sourceName?: string | null;
}
export interface ThreatStateAssessment {
  name: string;
  riskLevel: string | null;
  threatScore: number | null;
  confidence: string;
  lastUpdated: string;
  historicalStatistics: StateData;
  prediction: { trend?: string; [key: string]: unknown };
  recentIntelligence: string;
  cyberActivity: string;
  financialFraudActivity: string;
  emergingThreats: string[];
  executiveSummary: string;
  threatAssessment: string;
  policeRecommendations: string[];
  citizenRecommendations: string[];
  recentHeadlines: RetrievedSource[];
  supportingSources: RetrievedSource[];
  categoryScores: Record<ThreatFilter, number | null>;
}
export interface ForecastRequest {
  Crime_Rate_2022: number;
  Women_Crimes_2022: number;
  Chargesheet_Rate_2022: number;
}
export interface ForecastResponse extends PredictionResult {
  forecasted_threat_level: string;
}
export interface OfficerMessageRequest {
  message: string;
  conversationId: string;
}
export interface OfficerReply {
  reply: string;
  conversationId: string;
  retrieval?: {
    required: boolean;
    succeeded: boolean;
    query?: string;
    retrievedAt?: string;
    confidence: string;
    sources: RetrievedSource[];
    notice?: string | null;
  };
}
export interface ExecutiveBriefing {
  executiveSummary: string;
  majorNationalThreats: string;
  majorInternationalThreats: string;
  cybercrimeUpdates: string;
  financialFraudUpdates: string;
  emergingCrimeTrends: string;
  recommendedActions: string;
  riskLevel: string;
  confidence: string;
  retrievalTimestamp: string;
  retrievalRequired: boolean;
  retrievalSucceeded: boolean;
  status?: string;
  error?: string | null;
  warnings?: string[];
  partial?: boolean;
  notice?: string | null;
  sources: RetrievedSource[];
  confidenceEvidence?: {
    score: number;
    sourceCount: number;
    evidenceQuality: string;
    recency: string;
    assessment: string;
  };
  threatTimeline?: Array<{
    date: string;
    events: Array<{ title: string; summary: string; url: string }>;
  }>;
  severityMatrix?: Array<{ category: string; score: number; evidenceCount: number }>;
}
export interface PopulationEstimate {
  jurisdictionId: string;
  jurisdictionName: string;
  jurisdictionType: string;
  seriesId: string;
  sourceSeries: string;
  sourceEdition: string;
  projectionVariant: string;
  modelId: string;
  modelName: string;
  interpolationMethod: string;
  methodology: string;
  coverageQualification: string;
  coverageDescription: string;
  dataAvailable: boolean;
  unit: string;
  acceptedDemographicRevisionId: string;
  estimatedPopulation: number;
  estimatedPopulationRounded: number;
  estimationTimestamp: string;
  serverTimestamp: string;
  interpolationStatus: string;
  estimateClassification: string;
  isLiveMeasurement: boolean;
  isProjectionEstimate: boolean;
  slopePerSecond: number;
  netChangePerHour: number;
  netChangePerDay: number;
  netChangePerYear: number;
  annualizedGrowthPercent: number | null;
  interval: {
    startDate: string;
    startPopulation: number;
    endDate: string;
    endPopulation: number;
    elapsedSeconds: number;
    intervalSeconds: number;
  };
  validityBounds: {
    validFrom: string;
    validUntil: string;
  };
  provenance: {
    title: string | null;
    publisher: string | null;
    edition: string | null;
    url: string | null;
    publicationDate: string | null;
    retrievedAt: string | null;
    contentSha256: string | null;
    sourceAuthority: string | null;
  };
  uncertaintyDisclosure: string;
  limitations: string[];
  comparisonSeries?: {
    seriesId: string;
    sourceSeries: string;
    sourceEdition: string;
    estimatedPopulationRounded: number;
    netChangePerDay: number;
    slopePerSecond: number;
    differenceFromPrimary: number;
    methodologicalNote: string;
  };
  historicalDenominators?: Array<{
    year: number;
    populationPersons: number | null;
    femalePopulationPersons?: number | null;
    availability?: string;
    classification: string;
    derivedCrimeRatePer100k?: number;
    source?: string;
    qualityFlags?: string[];
    unavailableReason?: string | null;
  }>;
}

export interface PopulationJurisdictionsResponse {
  jurisdictions: Array<{
    jurisdictionId: string;
    name: string;
    jurisdictionType: string;
    estimatedPopulation: number;
    estimatedPopulationRounded: number;
    slopePerSecond: number;
    netChangePerDay: number;
    netChangePerYear: number;
    annualizedGrowthPercent: number | null;
    coverageQualification: string;
    coverageDescription: string;
    interval: PopulationEstimate["interval"];
    estimationTimestamp: string;
    serverTimestamp: string;
  }>;
  count: number;
  seriesId: string;
  acceptedDemographicRevisionId: string;
  serverTimestamp: string;
  limitations: string[];
}

export interface PopulationSeriesResponse {
  jurisdictionId: string;
  jurisdictionName: string;
  jurisdictionType: string;
  seriesId: string;
  sourceSeries: string;
  sourceEdition: string;
  modelId: string;
  coverageQualification: string;
  historicalAnchors: Array<{
    referenceDate: string;
    referenceYear: number;
    value: number;
    maleValue?: number | null;
    femaleValue?: number | null;
    originalValue: number;
    originalUnit: string;
    observationId: string;
    classification: string;
  }>;
  futureProjections: Array<{
    referenceDate: string;
    referenceYear: number;
    value: number;
    maleValue?: number | null;
    femaleValue?: number | null;
    originalValue: number;
    originalUnit: string;
    observationId: string;
    classification: string;
  }>;
  historicalDenominators: PopulationEstimate["historicalDenominators"];
  limitations: string[];
}

export interface PopulationMetadataResponse {
  acceptedDemographicRevisionId: string;
  publicationSequence: number;
  publishedAt: string | null;
  primaryNationalSeries: string;
  comparisonNationalSeries: string;
  models: Array<{
    id: string;
    modelName: string;
    seriesId: string;
    sourceSeries: string;
    sourceEdition: string;
    projectionVariant: string;
    methodology: string;
    interpolationMethod: string;
    validFrom: string;
    validUntil: string;
    uncertaintyDisclosure: string;
  }>;
  sources: Array<{
    id: string;
    title: string;
    publisher: string;
    edition: string;
    url: string;
    publicationDate?: string | null;
    retrievedAt?: string | null;
    contentSha256: string;
    sourceAuthority: string;
  }>;
  jurisdictionCoverageSummary: {
    totalJurisdictions: number;
    supported: number;
    byQualification: Record<string, number>;
  };
  synchronization: {
    state: string;
    cadenceSeconds: number;
    automaticPublicationEnabled: boolean;
    lastAttemptedCheck: string | null;
    lastSuccessfulCheck: string | null;
    nextScheduledCheck: string | null;
    lastFailureClassification: string | null;
    pendingDemographicReviewCount: number;
    sources: Array<{ id: string; status: string }>;
  };
  limitations: string[];
}

export interface ReportPacket {
  sourceMetadata?: Array<{
    title: string;
    table?: string;
    retrievedAt?: string;
    contentSha256?: string;
    publicationDateStatus?: string;
  }>;
  schemaVersion: number;
  scope: string;
  generatedAt: string;
  referencePeriod: string;
  metrics: DashboardKPIs;
  states: StateData[];
  source: string;
  sourceUrls: string[];
  limitations: string[];
  populationDenominator: string;
}

export const api = {
  getDataMetadata: () =>
    request<{
      categories?: Array<{ id: string; canonicalName: string }>;
      yearSelectionSupported?: boolean;
      availableYears: number[];
      latestAcceptedYear: number;
      sourceVerification: string;
      limitations: string[];
      sources: Array<{ title: string; url?: string; retrievedAt?: string }>;
      publicationDate?: string | null;
      ingestedAt?: string;
      synchronization?: {
        state: string;
        workerStatus: string;
        automaticPublicationEnabled: boolean;
        lastSuccessfulSourceCheck: string | null;
        lastAcceptedPublication: string | null;
        nextScheduledCheck: string | null;
        pendingReviewCount: number;
        lastFailureClassification: string | null;
      };
    }>("/api/data/metadata"),
  readiness: () => request<{ status: string }>("/health/ready"),
  getForecast: (target: string, scope: string) =>
    request<ForecastAvailability>(
      `/api/forecasts/availability?target=${encodeURIComponent(target)}&scope=${encodeURIComponent(scope)}`,
    ),
  getDashboardKPIs: () => request<DashboardKPIs>("/api/dashboard/kpis"),
  getCrimeRateChart: () => request<ChartDataPoint[]>("/api/dashboard/crime-rate"),
  getWomenCrimeChart: () => request<ChartDataPoint[]>("/api/dashboard/women-crime"),
  getChargesheetChart: () => request<ChartDataPoint[]>("/api/dashboard/chargesheet"),
  getTotalCrimeChart: () => request<ChartDataPoint[]>("/api/dashboard/total-crime"),
  getRiskDistribution: () => request<ChartDataPoint[]>("/api/dashboard/risk-distribution"),
  getTrend: () => request<ChartDataPoint[]>("/api/dashboard/trend"),
  getStates: () => request<string[]>("/states"),
  getMapData: () => request<StateData[]>("/map-data"),
  getThreatIntelligence: () => request<ThreatStateAssessment[]>("/api/threat-intelligence"),
  getStateThreatIntelligence: (state: string) =>
    request<ThreatStateAssessment>(`/api/threat-intelligence/${encodeURIComponent(state)}`),
  getStateDetails: (state: string) => request<StateData>(`/api/state/${encodeURIComponent(state)}`),
  compareStates: (first: string, second: string) =>
    request<ComparisonData>(`/compare/${encodeURIComponent(first)}/${encodeURIComponent(second)}`),
  getPrediction: (state: string) =>
    request<PredictionResult>(`/api/predict/${encodeURIComponent(state)}`),
  getKnowledgeGraph: (state: string, category?: string) =>
    request<KnowledgeGraphData>(
      `/api/graph/${encodeURIComponent(state)}${category ? `?category=${encodeURIComponent(category)}` : ""}`,
    ),
  chatWithOfficer: (data: OfficerMessageRequest) =>
    request<OfficerReply>("/api/officer", { method: "POST", body: JSON.stringify(data) }, true),
  getExecutiveBriefing: () => request<ExecutiveBriefing>("/api/executive-briefing"),
  getThreatForecast: (data: ForecastRequest) =>
    request<ForecastResponse>("/api/forecast", { method: "POST", body: JSON.stringify(data) }),
  getReport: (states?: string[]) =>
    request<ReportPacket>(
      `/api/report${states?.length ? `?states=${encodeURIComponent(states.join("|"))}` : ""}`,
    ),
  transcribeAudio: (audio: Blob) => {
    const form = new FormData();
    form.append("audio", audio, "audio.webm");
    return request<{ transcript: string }>(
      "/api/voice/transcribe",
      { method: "POST", body: form },
      true,
    );
  },
  synthesizeAudio: (text: string) =>
    request<Blob>(
      "/api/voice/synthesize",
      { method: "POST", body: JSON.stringify({ text }) },
      true,
      true,
    ),
  getNationalPopulation: (source?: string, at?: string) => {
    const params = new URLSearchParams();
    if (source) params.set("source", source);
    if (at) params.set("at", at);
    const qs = params.toString();
    return request<PopulationEstimate>(`/api/population/national${qs ? `?${qs}` : ""}`);
  },
  getJurisdictionPopulations: (at?: string) =>
    request<PopulationJurisdictionsResponse>(
      `/api/population/jurisdictions${at ? `?at=${encodeURIComponent(at)}` : ""}`,
    ),
  getJurisdictionPopulation: (state: string, at?: string) =>
    request<PopulationEstimate>(
      `/api/population/jurisdiction/${encodeURIComponent(state)}${at ? `?at=${encodeURIComponent(at)}` : ""}`,
    ),
  getPopulationSeries: (scope: string, source?: string, fromYear = 2011, toYear = 2036) => {
    const params = new URLSearchParams({ fromYear: String(fromYear), toYear: String(toYear) });
    if (source) params.set("source", source);
    return request<PopulationSeriesResponse>(
      `/api/population/series/${encodeURIComponent(scope)}?${params.toString()}`,
    );
  },
  getPopulationMetadata: () => request<PopulationMetadataResponse>("/api/population/metadata"),
  getPopulationGraph: (scope: string, source?: string) =>
    request<KnowledgeGraphData>(
      `/api/population/graph/${encodeURIComponent(scope)}${source ? `?source=${encodeURIComponent(source)}` : ""}`,
    ),
};
