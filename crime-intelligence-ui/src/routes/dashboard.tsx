import { createFileRoute } from "@tanstack/react-router";
import { ForecastPanel } from "@/components/ForecastPanel";
import { useQuery } from "@tanstack/react-query";
import { useRef, useState, useMemo, useEffect } from "react";
import {
  ShieldAlert,
  TrendingUp,
  Users,
  AlertTriangle,
  Download,
  Loader2,
  FileText,
  MapPin,
  BrainCircuit,
  RefreshCw,
  ChevronDown,
  ExternalLink,
  Clock,
  ShieldCheck,
} from "lucide-react";
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip as RechartsTooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { AppShell } from "../components/AppShell";
import { ExecutiveIntelligenceCenter } from "../components/ExecutiveIntelligenceCenter";
import { PopulationClockCard } from "../components/PopulationClock";
import { api, type ExecutiveBriefing } from "../lib/api";
import { formatMetric } from "../lib/metrics";
import { buildHistoricalReport } from "../lib/report";

const COLORS = ["#dc2626", "#f59e0b", "#b6bdc9", "#2fbf71", "#345e8c"];

function formatRelativeTime(milliseconds: number): string {
  const seconds = Math.max(0, Math.floor(milliseconds / 1000));
  if (seconds < 10) return "just now";
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  return `${Math.floor(minutes / 60)}h ago`;
}

function AnimatedMetric({ value }: { value: string | number }) {
  const numeric = typeof value === "number" ? value : Number(String(value).replace(/,/g, ""));
  const [display, setDisplay] = useState(Number.isFinite(numeric) ? 0 : value);
  useEffect(() => {
    if (!Number.isFinite(numeric)) {
      setDisplay(value);
      return;
    }
    let frame = 0;
    const started = performance.now();
    const tick = (now: number) => {
      const progress = Math.min((now - started) / 720, 1);
      setDisplay(
        progress === 1
          ? value
          : Math.round(numeric * (1 - Math.pow(1 - progress, 3))).toLocaleString("en-US"),
      );
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [numeric, value]);
  return <>{display}</>;
}

function KPICard({
  title,
  value,
  icon: Icon,
  trend,
  trendColor = "text-emerald-600",
}: {
  title: string;
  value: string | number;
  icon: any;
  trend?: string;
  trendColor?: string;
}) {
  return (
    <div
      title={`${title}: ${value}`}
      className="intelligence-card intelligence-card-hover bg-white/80 backdrop-blur-sm border border-black/[0.06] p-6 rounded-xl shadow-lg"
    >
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-medium text-[#666]">{title}</h3>
        <div className="p-2 bg-[#0891b2]/10 rounded-lg">
          <Icon className="h-5 w-5 text-[#0891b2]" />
        </div>
      </div>
      <div className="flex items-baseline space-x-2">
        <span className="text-2xl font-bold text-[#111]">
          <AnimatedMetric value={value} />
        </span>
        {trend && <span className={`text-xs font-medium ${trendColor}`}>{trend}</span>}
      </div>
    </div>
  );
}

const BRIEFING_SECTIONS: Array<{ key: keyof ExecutiveBriefing; label: string }> = [
  { key: "executiveSummary", label: "Executive Summary" },
  { key: "majorNationalThreats", label: "Major National Threats" },
  { key: "majorInternationalThreats", label: "Major International Threats" },
  { key: "cybercrimeUpdates", label: "Cybercrime Updates" },
  { key: "financialFraudUpdates", label: "Financial Fraud Updates" },
  { key: "emergingCrimeTrends", label: "Emerging Crime Trends" },
  { key: "recommendedActions", label: "Recommended Actions" },
];

function riskClasses(riskLevel: string): string {
  const risk = riskLevel.toLowerCase();
  if (risk.includes("critical") || risk.includes("high"))
    return "text-red-600 border-red-500/30 bg-red-500/10";
  if (risk.includes("moderate") || risk.includes("medium"))
    return "text-amber-600 border-amber-500/30 bg-amber-500/10";
  if (risk.includes("low")) return "text-emerald-600 border-emerald-500/30 bg-emerald-500/10";
  return "text-[#444] border-black/[0.06] bg-black/[0.02]";
}

function AnimatedSeverityBar({ score, tone }: { score: number; tone: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { threshold: 0.35 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  return (
    <div ref={ref} className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
      <div
        className={`h-full ${tone} transition-[width] duration-700 ease-out`}
        style={{ width: visible ? `${score}%` : "0%" }}
      />
    </div>
  );
}

function ExecutiveBriefingCard({
  briefing,
  isLoading,
  isFetching,
  error,
  onRefresh,
}: {
  briefing?: ExecutiveBriefing;
  isLoading: boolean;
  isFetching: boolean;
  error: unknown;
  onRefresh: () => void;
}) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [refreshStartedAt, setRefreshStartedAt] = useState<number | null>(null);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!isFetching) {
      setRefreshStartedAt(null);
      return;
    }
    setRefreshStartedAt(Date.now());
  }, [isFetching]);

  const relativeUpdated = briefing?.retrievalTimestamp
    ? formatRelativeTime(now - new Date(briefing.retrievalTimestamp).getTime())
    : "Awaiting synchronization";

  if (isLoading) {
    return (
      <div
        className="intelligence-card rounded-xl border border-black/[0.06] bg-white/80 p-6"
        aria-label="Loading executive intelligence briefing"
      >
        <div className="mb-5 flex items-center gap-3">
          <div className="briefing-skeleton h-10 w-10 rounded-lg" />
          <div className="space-y-2">
            <div className="briefing-skeleton h-4 w-64 rounded" />
            <div className="briefing-skeleton h-3 w-44 rounded" />
          </div>
        </div>
        <div className="grid gap-3 md:grid-cols-4">
          {Array.from({ length: 4 }, (_, index) => (
            <div key={index} className="briefing-skeleton h-16 rounded-lg" />
          ))}
        </div>
        <div className="mt-5 grid gap-3 md:grid-cols-2">
          {Array.from({ length: 4 }, (_, index) => (
            <div key={index} className="briefing-skeleton h-20 rounded-lg" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !briefing) {
    return (
      <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-6 text-sm text-[#92400e]">
        Executive briefing is temporarily unavailable. Existing dashboard analytics remain
        available.
      </div>
    );
  }

  const refreshSteps = [
    "Reading historical database",
    "Checking coverage",
    "Aggregating registered counts",
    "Formatting historical briefing",
  ];
  const refreshProgress = refreshStartedAt
    ? Math.min(Math.floor((now - refreshStartedAt) / 650), refreshSteps.length - 1)
    : 0;

  return (
    <section className="intelligence-card intelligence-card-hover rounded-xl border border-black/[0.06] bg-white/60 p-6 shadow-lg backdrop-blur-md page-enter">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="rounded-lg border border-[#0891b2]/20 bg-cyan-500/10 p-2">
            <ShieldCheck className="h-5 w-5 text-[#0891b2]" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-[#111]">Executive Intelligence Briefing</h2>
            <p className="text-xs text-[#666]">
              Annual database briefing - selected reporting period - no live retrieval
            </p>
          </div>
        </div>
        <button
          onClick={onRefresh}
          disabled={isFetching}
          className="flex items-center gap-2 rounded-lg border border-black/[0.06] px-3 py-2 text-xs font-semibold text-[#444] transition-all duration-200 hover:-translate-y-0.5 hover:bg-cyan-500/10 hover:text-[#0891b2] active:translate-y-0 disabled:opacity-50"
          title="Refresh executive briefing"
          aria-label="Refresh executive briefing"
        >
          <RefreshCw className={`h-4 w-4 ${isFetching ? "animate-spin" : ""}`} /> Refresh
        </button>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-3 text-xs">
        <span
          className={`rounded-full border px-3 py-1 font-bold uppercase tracking-wider ${riskClasses(briefing.riskLevel)}`}
        >
          Risk: {briefing.riskLevel}
        </span>
        <span className="rounded-full border border-blue-500/30 bg-[#0891b2]/10 px-3 py-1 text-[#0c4a6e]">
          Confidence: {briefing.confidence}
        </span>
        <span
          title={`Response generated ${new Date(briefing.retrievalTimestamp).toLocaleString()}; selected annual reference period`}
          className="flex items-center gap-2 text-[#666]"
        >
          <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500 shadow-[0_0_10px_rgba(16,185,129,0.3)]" />{" "}
          HISTORICAL <span className="text-[#888]">- generated {relativeUpdated}</span>
        </span>
        <span className="text-[#888]">
          {briefing.sources.length} verified external sources; live feeds unavailable
        </span>
      </div>

      {isFetching && (
        <div
          className="mt-4 rounded-lg border border-cyan-200 bg-cyan-50 p-3"
          role="status"
          aria-live="polite"
        >
          <p className="text-xs font-semibold text-[#0891b2]">Analyzing intelligence...</p>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
            {refreshSteps.map((step, index) => (
              <span
                key={step}
                className={`text-[11px] ${index <= refreshProgress ? "text-emerald-600" : "text-[#888]"}`}
              >
                {index <= refreshProgress ? "✓" : "○"} {step}
              </span>
            ))}
          </div>
        </div>
      )}

      {briefing.notice && (
        <p className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-[#92400e]">
          {briefing.notice}
        </p>
      )}

      {briefing.confidenceEvidence && (
        <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
          <div className="rounded-lg border border-cyan-200 bg-cyan-50 p-3">
            <p className="text-[10px] uppercase tracking-wider text-[#888]">Confidence score</p>
            <p className="mt-1 text-xl font-bold text-[#0891b2]">
              {briefing.confidenceEvidence.score}/100
            </p>
          </div>
          <div className="rounded-lg border border-black/[0.06] bg-[#f8f8f8] p-3">
            <p className="text-[10px] uppercase tracking-wider text-[#888]">Sources</p>
            <p className="mt-1 text-xl font-bold text-[#111]">
              {briefing.confidenceEvidence.sourceCount}
            </p>
          </div>
          <div className="rounded-lg border border-black/[0.06] bg-[#f8f8f8] p-3">
            <p className="text-[10px] uppercase tracking-wider text-[#888]">Evidence quality</p>
            <p className="mt-1 text-sm font-bold text-[#111]">
              {briefing.confidenceEvidence.evidenceQuality}
            </p>
          </div>
          <div className="rounded-lg border border-black/[0.06] bg-[#f8f8f8] p-3">
            <p className="text-[10px] uppercase tracking-wider text-[#888]">Recency</p>
            <p className="mt-1 text-sm font-bold text-[#111]">
              {briefing.confidenceEvidence.recency}
            </p>
          </div>
          <p className="col-span-2 text-xs leading-5 text-[#666] md:col-span-4">
            {briefing.confidenceEvidence.assessment}
          </p>
        </div>
      )}

      <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-2">
        {BRIEFING_SECTIONS.map(({ key, label }, sectionIndex) => {
          const isExpanded = Boolean(expanded[key]);
          return (
            <article
              key={key}
              className="intelligence-card intelligence-card-hover rounded-lg border border-black/[0.06] bg-[#f8f8f8] page-enter"
              style={{ animationDelay: `${sectionIndex * 45}ms` }}
            >
              <button
                onClick={() => setExpanded((current) => ({ ...current, [key]: !isExpanded }))}
                className="flex w-full items-center justify-between gap-3 p-4 text-left transition-colors hover:bg-black/5 active:bg-black/10"
              >
                <span className="text-sm font-semibold text-[#111]">{label}</span>
                <ChevronDown
                  className={`h-4 w-4 text-[#888] transition-transform ${isExpanded ? "rotate-180" : ""}`}
                />
              </button>
              <div
                className={`grid transition-[grid-template-rows,opacity] duration-300 ease-out ${isExpanded ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"}`}
              >
                <div className="min-h-0 overflow-hidden">
                  <p className="border-t border-black/[0.04] px-4 pb-4 pt-3 text-sm leading-6 text-[#666]">
                    {String(briefing[key])}
                  </p>
                </div>
              </div>
            </article>
          );
        })}
      </div>

      <div className="mt-5 border-t border-black/[0.06] pt-4">
        {briefing.severityMatrix && briefing.severityMatrix.length > 0 && (
          <div className="mb-5">
            <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#888]">
              Intelligence Severity Matrix
            </h3>
            <div className="grid grid-cols-1 gap-2 md:grid-cols-5">
              {briefing.severityMatrix.map((item) => (
                <div
                  key={item.category}
                  className="intelligence-card intelligence-card-hover rounded-lg border border-black/[0.06] bg-[#f8f8f8] p-3"
                >
                  <div className="flex justify-between gap-2 text-xs text-[#666]">
                    <span>{item.category}</span>
                    <strong
                      className={
                        item.score >= 70
                          ? "text-red-600"
                          : item.score >= 40
                            ? "text-amber-600"
                            : "text-emerald-600"
                      }
                    >
                      {item.score}
                    </strong>
                  </div>
                  <AnimatedSeverityBar
                    score={item.score}
                    tone={
                      item.score >= 70
                        ? "bg-red-500"
                        : item.score >= 40
                          ? "bg-amber-500"
                          : "bg-emerald-500"
                    }
                  />
                </div>
              ))}
            </div>
          </div>
        )}
        {briefing.threatTimeline && briefing.threatTimeline.length > 0 && (
          <div className="mb-5">
            <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#888]">
              Threat Timeline
            </h3>
            <div className="space-y-3 border-l border-[#0891b2]/20 pl-4">
              {briefing.threatTimeline.map((day) => (
                <div key={day.date}>
                  <p className="text-xs font-bold text-[#0891b2]">{day.date}</p>
                  {day.events.map((event) => (
                    <a
                      key={event.url}
                      href={event.url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 block text-xs text-[#666] hover:text-[#111]"
                    >
                      <span className="font-semibold text-[#111]">{event.title}</span>
                      <span className="ml-2">{event.summary}</span>
                    </a>
                  ))}
                </div>
              ))}
            </div>
          </div>
        )}
        <ExecutiveIntelligenceCenter briefing={briefing} />
        <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#888]">
          Sources Consulted
        </h3>
        <div className="space-y-2">
          {briefing.sources.length === 0 ? (
            <p className="text-xs text-[#888]">No public sources were verified.</p>
          ) : (
            briefing.sources.map((source) => (
              <a
                key={`${source.url}-${source.title}`}
                href={source.url}
                target="_blank"
                rel="noreferrer"
                className="flex items-start gap-2 text-xs text-[#444] hover:text-[#111]"
              >
                <ExternalLink className="mt-0.5 h-3 w-3 flex-shrink-0" />
                <span>
                  {source.title}
                  <span className="ml-2 text-[#888]">
                    {source.publicationDate
                      ? new Date(source.publicationDate).toLocaleDateString()
                      : "Date unavailable"}
                    {source.sourceName ? ` · ${source.sourceName}` : ""}
                  </span>
                </span>
              </a>
            ))
          )}
        </div>
      </div>
    </section>
  );
}

function DashboardComponent() {
  const reportRef = useRef<HTMLDivElement>(null);
  const [isExporting, setIsExporting] = useState(false);
  const [reportError, setReportError] = useState<string | null>(null);
  const [selectedRegion, setSelectedRegion] = useState("All");
  const {
    data: rawStatesData,
    isLoading,
    error,
  } = useQuery({ queryKey: ["states-data"], queryFn: api.getMapData });
  const statesData = rawStatesData ?? [];
  const activeData =
    selectedRegion === "All" ? statesData : statesData.filter((s) => s.name === selectedRegion);
  const reportQuery = useQuery({
    queryKey: ["historical-report", selectedRegion],
    queryFn: () => api.getReport(selectedRegion === "All" ? undefined : [selectedRegion]),
  });
  const totalIncidents = reportQuery.data?.metrics.totalCrime;
  const totalWomenCrimes = reportQuery.data?.metrics.totalWomenCrime;
  const avgCrimeRate = formatMetric(
    selectedRegion === "All"
      ? reportQuery.data?.metrics.derivedCrimeRate
      : activeData[0]?.crimeRate,
    2,
  );
  const top5CrimeStates = activeData
    .filter((s) => s.crimeRate !== null)
    .slice()
    .sort((a, b) => b.crimeRate! - a.crimeRate!)
    .slice(0, 5);
  const reportYear = reportQuery.data?.metrics.referenceYear;
  const historicalData = (reportQuery.data?.metrics.history ?? []).flatMap((row) =>
    row.year === 2024 ? [{ name: "Classification change", value: null }, row] : [row],
  );
  const riskDistribution = Object.entries(
    activeData.reduce<Record<string, number>>((counts, s) => {
      if (s.prediction?.status === "experimental" && s.prediction.risk)
        counts[s.prediction.risk] = (counts[s.prediction.risk] ?? 0) + 1;
      return counts;
    }, {}),
  ).map(([name, value]) => ({ name, value }));
  const { data: forecastData, isLoading: isForecasting } = useQuery({
    queryKey: ["legacy-classification", selectedRegion],
    queryFn: () => api.getPrediction(selectedRegion),
    enabled: selectedRegion !== "All",
  });
  const briefingQuery = useQuery({
    queryKey: ["executive-briefing"],
    queryFn: api.getExecutiveBriefing,
    staleTime: 300000,
  });
  const threatLevel = forecastData?.risk?.toUpperCase() ?? "UNAVAILABLE";
  const threatColor = "text-white";
  const handleExportPDF = async () => {
    setIsExporting(true);
    setReportError(null);
    try {
      const packet = await api.getReport(selectedRegion === "All" ? undefined : [selectedRegion]);
      buildHistoricalReport(packet).save(
        `CrimeIntel_Historical_${selectedRegion}_${new Date().toISOString().slice(0, 10)}.pdf`,
      );
    } catch {
      setReportError(
        "Report unavailable. Historical data could not be verified; no PDF was generated.",
      );
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <AppShell
      title="Intelligence Dashboard"
      subtitle="Accepted annual registered-crime statistics. Reporting periods and classification limitations are explicit."
    >
      <div className="p-6 md:p-8 max-w-7xl mx-auto animate-in fade-in duration-500">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-6 bg-white/80 p-4 rounded-xl border border-black/[0.06] backdrop-blur-sm">
          <div className="flex items-center space-x-3">
            <div className="p-2 bg-blue-500/20 rounded-lg">
              <MapPin className="h-5 w-5 text-[#0891b2]" />
            </div>
            <select
              value={selectedRegion}
              onChange={(e) => setSelectedRegion(e.target.value)}
              className="bg-white border border-black/[0.08] rounded-lg px-4 py-2 text-sm text-[#111] font-medium focus:ring-2 focus:ring-blue-500 outline-none cursor-pointer hover:bg-black/5 transition-colors"
            >
              <option value="All">National Overview (All Regions)</option>
              {[...statesData]
                .sort((a, b) => a.name.localeCompare(b.name))
                .map((state) => (
                  <option key={state.name} value={state.name}>
                    {state.name}
                  </option>
                ))}
            </select>
          </div>

          <button
            onClick={handleExportPDF}
            disabled={
              isExporting || isLoading || !!error || !reportQuery.data?.metrics.coverage.complete
            }
            className="flex items-center px-4 py-2 bg-blue-600 hover:bg-blue-500 text-[#111] rounded-lg text-sm font-bold transition-all outline-none focus:ring-2 focus:ring-blue-400 disabled:opacity-50 shadow-lg shadow-blue-900/20"
          >
            {isExporting ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Download className="h-4 w-4 mr-2" />
            )}
            {isExporting ? "Generating Briefing..." : "Export Briefing"}
          </button>
        </div>

        {reportError && (
          <p role="alert" className="mb-4 text-sm text-red-600">
            {reportError}
          </p>
        )}
        <p className="mb-4 text-xs text-[#666]">
          {reportQuery.data?.source ?? "Source coverage unavailable."}
          Registered crimes are reported cases; current crime intelligence is unavailable.
        </p>
        <div className="mb-6">
          <ExecutiveBriefingCard
            briefing={briefingQuery.data}
            isLoading={briefingQuery.isLoading}
            isFetching={briefingQuery.isFetching}
            error={briefingQuery.error}
            onRefresh={() => void briefingQuery.refetch()}
          />
        </div>

        <ForecastPanel scope={selectedRegion} />
        <div ref={reportRef} className="space-y-6 pb-4 bg-[#fafafa] p-2 rounded-xl">
          {isLoading ? (
            <div className="h-64 flex items-center justify-center border border-black/[0.04] rounded-xl bg-white/20">
              <div className="flex flex-col items-center space-y-4">
                <Loader2 className="h-8 w-8 text-blue-500 animate-spin" />
                <span className="text-[#666] font-mono text-sm uppercase tracking-widest">
                  Compiling Database Vectors...
                </span>
              </div>
            </div>
          ) : error ? (
            <div className="p-4 bg-red-900/20 border border-red-500/30 rounded-lg text-red-600">
              Failed to load dashboard metrics. Ensure the core API is online.
            </div>
          ) : (
            <>
              {/* AI Forecasting Banner */}
              <div className="bg-gradient-to-r from-indigo-950 to-slate-900 border border-indigo-500/30 p-6 rounded-xl shadow-2xl relative overflow-hidden z-10 flex flex-col md:flex-row items-center justify-between gap-6">
                <div className="absolute top-0 right-0 w-64 h-64 bg-indigo-500/10 rounded-full blur-3xl -translate-y-1/2 translate-x-1/3"></div>

                <div className="relative z-10 flex items-center space-x-4">
                  <div className="p-3 bg-indigo-500/20 rounded-xl border border-indigo-500/30">
                    <BrainCircuit className="h-8 w-8 text-indigo-400" />
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-white tracking-wide">
                      Legacy Experimental Classification
                    </h2>
                    <p className="text-white/80 text-sm mt-1">
                      Historical 2020-2022 features; not validated future risk. Select one
                      jurisdiction; no national average is classified.
                    </p>
                  </div>
                </div>

                <div className="relative z-10 flex flex-col items-end">
                  <span className="text-xs font-mono text-white/70 mb-1 uppercase tracking-widest">
                    Experimental model label
                  </span>
                  {isForecasting ? (
                    <div className="flex items-center space-x-3 text-indigo-400">
                      <Loader2 className="h-6 w-6 animate-spin" />
                      <span className="font-mono text-sm">CALCULATING...</span>
                    </div>
                  ) : (
                    <span
                      className={`text-4xl font-black uppercase tracking-widest ${threatColor}`}
                    >
                      {threatLevel}
                    </span>
                  )}
                </div>
              </div>

              <div className="mb-2">
                <PopulationClockCard
                  scope={selectedRegion === "All" ? "national" : selectedRegion}
                  compact
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 relative z-10">
                <KPICard
                  title={`Registered Crimes (${reportYear ?? "?"})`}
                  value={formatMetric(totalIncidents)}
                  icon={AlertTriangle}
                  trend={selectedRegion === "All" ? "National Total" : "State Total"}
                  trendColor="text-[#0891b2]"
                />
                <KPICard
                  title={
                    selectedRegion === "All"
                      ? `Derived ${reportYear ?? "?"} Crime Rate`
                      : `Published ${reportYear ?? "?"} Crime Rate`
                  }
                  value={avgCrimeRate}
                  icon={TrendingUp}
                  trend="Per 100,000 persons"
                />
                <KPICard
                  title="Crimes Against Women"
                  value={formatMetric(totalWomenCrimes)}
                  icon={Users}
                />
                <KPICard
                  title="Jurisdiction Coverage"
                  value={
                    reportQuery.data
                      ? `${reportQuery.data.metrics.coverage.jurisdictions}/${reportQuery.data.metrics.coverage.expected}`
                      : "Data unavailable"
                  }
                  icon={ShieldAlert}
                  trend="Historical coverage"
                />
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 relative z-10">
                <div className="bg-white/80 backdrop-blur-sm border border-black/[0.06] p-6 rounded-xl shadow-lg">
                  <div className="flex items-center space-x-2 mb-6">
                    <TrendingUp className="h-5 w-5 text-[#0891b2]" />
                    <h3 className="text-base font-bold text-[#111]">
                      {selectedRegion === "All"
                        ? "Highest Crime Rate Regions"
                        : `${selectedRegion} Crime Rate`}
                    </h3>
                  </div>
                  <div className="h-[300px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={top5CrimeStates}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                        <XAxis
                          dataKey="name"
                          stroke="#64748b"
                          fontSize={12}
                          tickLine={false}
                          axisLine={false}
                        />
                        <YAxis stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
                        <RechartsTooltip
                          contentStyle={{
                            backgroundColor: "#ffffff",
                            borderColor: "#e5e7eb",
                            color: "#111111",
                          }}
                          itemStyle={{ color: "#60a5fa" }}
                        />
                        <Bar dataKey="crimeRate" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="bg-white/80 backdrop-blur-sm border border-black/[0.06] p-6 rounded-xl shadow-lg">
                  <div className="flex items-center space-x-2 mb-6">
                    <ShieldAlert className="h-5 w-5 text-[#0891b2]" />
                    <h3 className="text-base font-bold text-[#111]">
                      {selectedRegion === "All"
                        ? "Experimental Model Labels (2022)"
                        : `${selectedRegion} Experimental Label`}
                    </h3>
                  </div>
                  <div className="h-[300px] w-full flex items-center justify-center relative">
                    {riskDistribution.length === 0 && (
                      <p className="absolute text-sm text-[#666]">Data unavailable</p>
                    )}
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={riskDistribution}
                          cx="50%"
                          cy="50%"
                          innerRadius={80}
                          outerRadius={110}
                          paddingAngle={5}
                          dataKey="value"
                          stroke="none"
                        >
                          {riskDistribution.map((entry, index) => (
                            <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                          ))}
                        </Pie>
                        <RechartsTooltip
                          contentStyle={{
                            backgroundColor: "#ffffff",
                            borderColor: "#e5e7eb",
                            color: "#111111",
                          }}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="bg-white/80 backdrop-blur-sm border border-black/[0.06] p-6 rounded-xl shadow-lg lg:col-span-2">
                  <div className="flex items-center space-x-2 mb-6">
                    <FileText className="h-5 w-5 text-[#0891b2]" />
                    <h3 className="text-base font-bold text-[#111]">
                      {selectedRegion === "All"
                        ? "Registered Crime History (classification break shown)"
                        : `${selectedRegion} Registered Crime History`}
                    </h3>
                  </div>
                  <div className="h-[300px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={historicalData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                        <XAxis
                          dataKey="name"
                          stroke="#64748b"
                          fontSize={12}
                          tickLine={false}
                          axisLine={false}
                        />
                        <YAxis
                          stroke="#64748b"
                          fontSize={12}
                          tickLine={false}
                          axisLine={false}
                          domain={[0, "auto"]}
                        />
                        <RechartsTooltip
                          contentStyle={{
                            backgroundColor: "#ffffff",
                            borderColor: "#e5e7eb",
                            color: "#111111",
                          }}
                          itemStyle={{ color: "#ef4444" }}
                        />
                        <Line
                          type="monotone"
                          dataKey="value"
                          stroke="#ef4444"
                          strokeWidth={3}
                          dot={{ r: 6, fill: "#0f172a", stroke: "#ef4444", strokeWidth: 2 }}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </AppShell>
  );
}

export const Route = createFileRoute("/dashboard")({
  component: DashboardComponent,
});
