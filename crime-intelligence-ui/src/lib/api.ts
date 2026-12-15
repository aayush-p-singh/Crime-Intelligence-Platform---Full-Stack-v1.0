import { supabase } from "./supabase";
import { createApiClient } from "./http";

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
  const statistical =
    /^\/(map-data|states|state\/|compare\/|api\/(dashboard|charts|state\/|graph\/|report|predict\/|threat-intelligence|executive-briefing|officer))/.test(
      endpoint,
    );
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
};
