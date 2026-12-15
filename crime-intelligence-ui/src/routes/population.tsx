import { createFileRoute } from "@tanstack/react-router";
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertCircle,
  CalendarClock,
  Database,
  ExternalLink,
  GitBranch,
  Globe,
  Info,
  Loader2,
  Search,
  Users,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "../components/AppShell";
import { PopulationClockCard } from "../components/PopulationClock";
import { COVERAGE_BADGE_LABELS } from "../lib/populationClock";
import { api } from "../lib/api";

function PopulationPage() {
  const [nationalSource, setNationalSource] = useState<"mohfw-ncp-2020" | "un-wpp-2024-medium">(
    "un-wpp-2024-medium",
  );
  const [selectedScope, setSelectedScope] = useState<string>("national");
  const [search, setSearch] = useState("");
  const [evalInput, setEvalInput] = useState("2026-12-15T23:41:56+05:30");
  const [evaluatedAt, setEvaluatedAt] = useState<string | null>(null);

  const nationalQuery = useQuery({
    queryKey: ["population-national", nationalSource],
    queryFn: () => api.getNationalPopulation(nationalSource),
    refetchInterval: 60000,
    staleTime: 30000,
  });

  const jurisdictionsQuery = useQuery({
    queryKey: ["population-jurisdictions"],
    queryFn: () => api.getJurisdictionPopulations(),
    staleTime: 60000,
  });

  const activeSeriesSource = selectedScope === "national" ? nationalSource : "mohfw-ncp-2020";

  const seriesQuery = useQuery({
    queryKey: ["population-series", selectedScope, activeSeriesSource],
    queryFn: () => api.getPopulationSeries(selectedScope, activeSeriesSource, 2011, 2036),
    staleTime: 60000,
  });

  const metadataQuery = useQuery({
    queryKey: ["population-metadata"],
    queryFn: api.getPopulationMetadata,
    staleTime: 60000,
  });

  const evalQuery = useQuery({
    queryKey: ["population-evaluate", selectedScope, activeSeriesSource, evaluatedAt],
    queryFn: () =>
      selectedScope === "national"
        ? api.getNationalPopulation(activeSeriesSource, evaluatedAt!)
        : api.getJurisdictionPopulation(selectedScope, evaluatedAt!),
    enabled: Boolean(evaluatedAt),
    retry: false,
  });

  const chartData = useMemo(() => {
    const s = seriesQuery.data;
    if (!s) return [];
    const byDate: Record<
      string,
      { label: string; year: number; historical: number | null; projected: number | null }
    > = {};
    const all = [...s.historicalAnchors, ...s.futureProjections];
    // Plot July 1 (mid-year) checkpoints for clean annual trajectory while keeping boundary bridge
    const julyPoints = all.filter((pt) => pt.referenceDate.includes("-07-01"));
    const lastHistIdx = julyPoints.reduce(
      (acc, pt, idx) => (pt.classification === "historical-projection-anchor" ? idx : acc),
      -1,
    );
    julyPoints.forEach((pt, idx) => {
      const key = String(pt.referenceYear);
      const isHistorical = pt.classification === "historical-projection-anchor";
      byDate[key] = {
        label: key,
        year: pt.referenceYear,
        historical: isHistorical ? pt.value : null,
        projected: !isHistorical || idx === lastHistIdx ? pt.value : null,
      };
    });
    return Object.values(byDate).sort((a, b) => a.year - b.year);
  }, [seriesQuery.data]);

  const filteredJurisdictions = useMemo(() => {
    const list = jurisdictionsQuery.data?.jurisdictions ?? [];
    const q = search.trim().toLowerCase();
    if (!q) return list;
    return list.filter(
      (j) => j.name.toLowerCase().includes(q) || j.coverageQualification.toLowerCase().includes(q),
    );
  }, [jurisdictionsQuery.data, search]);

  const currentYear = String(new Date().getFullYear());

  return (
    <AppShell
      title="Population Intelligence Engine"
      subtitle="Deterministic demographic projection engine, continuous model clock, and source-qualified State/UT denominators."
    >
      <div className="p-6 md:p-8 max-w-7xl mx-auto space-y-6">
        {/* Source selection & methodological separation */}
        <div className="bg-white/85 border border-black/[0.06] rounded-2xl p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-bold text-[#111] flex items-center gap-2">
              <Globe className="h-4 w-4 text-[#0891b2]" />
              National Demographic Series Policy
            </h2>
            <p className="text-xs text-[#666] mt-1 max-w-2xl">
              UN WPP 2024 Medium (28th Edition) is the default national clock for India
              (incorporating 2011–2023 fertility/mortality and international migration). MoHFW
              Technical Group (July 2020) remains canonical for all 36 States/UTs and is preserved
              separately as the nationally consistent GoI comparison series.
            </p>
          </div>
          <div className="flex items-center gap-2 bg-black/[0.03] p-1 rounded-xl border border-black/[0.06]">
            <button
              onClick={() => setNationalSource("un-wpp-2024-medium")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                nationalSource === "un-wpp-2024-medium"
                  ? "bg-[#111] text-white"
                  : "text-[#555] hover:text-[#111]"
              }`}
            >
              UN WPP 2024 Medium (National Default)
            </button>
            <button
              onClick={() => setNationalSource("mohfw-ncp-2020")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                nationalSource === "mohfw-ncp-2020"
                  ? "bg-[#111] text-white"
                  : "text-[#555] hover:text-[#111]"
              }`}
            >
              MoHFW NCP 2011–2036 (GoI &amp; State Canonical)
            </button>
          </div>
        </div>

        {/* Live National Clock */}
        <PopulationClockCard scope="national" source={nationalSource} showLink={false} />

        {/* National KPI breakdown + Comparison card */}
        {nationalQuery.data && (
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="bg-white/85 border border-black/[0.06] rounded-xl p-4 shadow-sm">
              <p className="text-[10px] font-mono uppercase tracking-wider text-[#666]">
                Model Net Growth / Day
              </p>
              <p className="text-xl font-bold font-mono text-[#111] mt-1 tabular-nums">
                {nationalQuery.data.netChangePerDay >= 0 ? "+" : ""}
                {Math.round(nationalQuery.data.netChangePerDay).toLocaleString("en-IN")}
              </p>
              <p className="text-[11px] text-[#666] mt-1">
                {nationalQuery.data.netChangePerHour >= 0 ? "+" : ""}
                {Math.round(nationalQuery.data.netChangePerHour).toLocaleString("en-IN")} / hour
              </p>
            </div>
            <div className="bg-white/85 border border-black/[0.06] rounded-xl p-4 shadow-sm">
              <p className="text-[10px] font-mono uppercase tracking-wider text-[#666]">
                Annualized Segment Rate
              </p>
              <p className="text-xl font-bold font-mono text-[#111] mt-1 tabular-nums">
                {nationalQuery.data.annualizedGrowthPercent !== null
                  ? `${nationalQuery.data.annualizedGrowthPercent.toFixed(3)}%`
                  : "Unavailable"}
              </p>
              <p className="text-[11px] text-[#666] mt-1">
                {Math.round(nationalQuery.data.netChangePerYear).toLocaleString("en-IN")} / year
              </p>
            </div>
            <div className="bg-white/85 border border-black/[0.06] rounded-xl p-4 shadow-sm">
              <p className="text-[10px] font-mono uppercase tracking-wider text-[#666]">
                Active Reference Interval
              </p>
              <p className="text-sm font-bold font-mono text-[#111] mt-1">
                {nationalQuery.data.interval.startDate.slice(0, 10)} →{" "}
                {nationalQuery.data.interval.endDate.slice(0, 10)}
              </p>
              <p className="text-[11px] text-[#666] mt-1">
                {nationalQuery.data.interval.startPopulation.toLocaleString("en-IN")} →{" "}
                {nationalQuery.data.interval.endPopulation.toLocaleString("en-IN")}
              </p>
            </div>
            <div className="bg-white/85 border border-black/[0.06] rounded-xl p-4 shadow-sm">
              <p className="text-[10px] font-mono uppercase tracking-wider text-[#666]">
                Coverage Horizon
              </p>
              <p className="text-sm font-bold font-mono text-[#111] mt-1">
                {nationalQuery.data.validityBounds.validFrom.slice(0, 10)} →{" "}
                {nationalQuery.data.validityBounds.validUntil.slice(0, 10)}
              </p>
              <p className="text-[11px] text-[#666] mt-1">No extrapolation beyond horizon</p>
            </div>
          </div>
        )}

        {nationalQuery.data?.comparisonSeries && (
          <div className="bg-[#0891b2]/[0.04] border border-[#0891b2]/20 rounded-xl p-4 text-xs text-[#333] flex flex-wrap items-center justify-between gap-3">
            <div>
              <strong className="text-[#0891b2]">Series Comparison:</strong>{" "}
              {nationalQuery.data.comparisonSeries.sourceSeries} estimates{" "}
              <strong className="font-mono">
                {nationalQuery.data.comparisonSeries.estimatedPopulationRounded.toLocaleString(
                  "en-IN",
                )}
              </strong>{" "}
              (Δ {nationalQuery.data.comparisonSeries.differenceFromPrimary >= 0 ? "+" : ""}
              {nationalQuery.data.comparisonSeries.differenceFromPrimary.toLocaleString(
                "en-IN",
              )}{" "}
              persons). {nationalQuery.data.comparisonSeries.methodologicalNote}
            </div>
          </div>
        )}

        {/* Trajectory chart + Interactive Timestamp Evaluator */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 bg-white/85 border border-black/[0.06] rounded-2xl p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <h3 className="text-base font-bold text-[#111]">
                  Historical Anchors vs. Future Projections (2011–2036)
                </h3>
                <p className="text-xs text-[#666]">
                  Scope:{" "}
                  <strong className="uppercase">
                    {selectedScope === "national" ? "India (National)" : selectedScope}
                  </strong>{" "}
                  · Solid cyan: historical anchor points · Dashed green: future projections
                </p>
              </div>
              {selectedScope !== "national" && (
                <button
                  onClick={() => setSelectedScope("national")}
                  className="px-3 py-1.5 rounded-lg border border-black/[0.08] text-xs font-medium text-[#333] hover:bg-black/5"
                >
                  Reset to National
                </button>
              )}
            </div>

            {seriesQuery.isLoading ? (
              <div className="h-72 flex items-center justify-center text-xs text-[#666]">
                <Loader2 className="h-5 w-5 animate-spin mr-2 text-[#0891b2]" /> Loading
                trajectory...
              </div>
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
                    <XAxis dataKey="label" stroke="#64748b" fontSize={11} />
                    <YAxis
                      stroke="#64748b"
                      fontSize={11}
                      tickFormatter={(v) =>
                        v >= 1_000_000_000
                          ? `${(v / 1_000_000_000).toFixed(2)}B`
                          : v >= 1_000_000
                            ? `${(v / 1_000_000).toFixed(1)}M`
                            : `${(v / 1_000).toFixed(0)}k`
                      }
                    />
                    <RechartsTooltip
                      formatter={(val: unknown) =>
                        typeof val === "number" ? val.toLocaleString("en-IN") : "Unavailable"
                      }
                    />
                    <Legend />
                    <ReferenceLine
                      x={currentYear}
                      stroke="#FF9933"
                      strokeDasharray="4 4"
                      label={{ value: "Current", position: "top", fontSize: 10, fill: "#b45309" }}
                    />
                    <Line
                      type="monotone"
                      dataKey="historical"
                      name="Historical Anchor (1 Jul)"
                      stroke="#0891b2"
                      strokeWidth={2.5}
                      dot={false}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="projected"
                      name="Future Projection (1 Jul)"
                      stroke="#138808"
                      strokeWidth={2.5}
                      strokeDasharray="6 4"
                      dot={false}
                      connectNulls={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            {/* Historical Crime Denominator Context for Selected Scope */}
            {seriesQuery.data?.historicalDenominators &&
              seriesQuery.data.historicalDenominators.length > 0 && (
                <div className="mt-4 pt-4 border-t border-black/[0.06]">
                  <h4 className="text-[11px] font-mono uppercase tracking-wider text-[#666] mb-2">
                    Historical Crime-Rate Denominators (Kept Separate from Live Clock)
                  </h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {seriesQuery.data.historicalDenominators.map((d) => (
                      <div
                        key={d.year}
                        className="p-2.5 rounded-lg bg-black/[0.02] border border-black/[0.05] text-xs"
                      >
                        <div className="flex justify-between font-mono font-semibold text-[#111]">
                          <span>{d.year}</span>
                          <span>
                            {d.populationPersons !== null
                              ? d.populationPersons.toLocaleString("en-IN")
                              : "Unavailable"}
                          </span>
                        </div>
                        <p className="text-[10px] text-[#666] mt-0.5">{d.classification}</p>
                        {d.derivedCrimeRatePer100k !== undefined && (
                          <p className="text-[10px] text-[#0891b2] mt-0.5 font-mono">
                            Derived 2023 rate: {d.derivedCrimeRatePer100k} / 100k (MoHFW Jul 1 join)
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
          </div>

          {/* Timestamp Evaluator */}
          <div className="bg-white/85 border border-black/[0.06] rounded-2xl p-6 shadow-sm flex flex-col justify-between">
            <div>
              <h3 className="text-base font-bold text-[#111] flex items-center gap-2">
                <CalendarClock className="h-4 w-4 text-[#0891b2]" />
                Deterministic Timestamp Evaluator
              </h3>
              <p className="text-xs text-[#666] mt-1">
                Evaluate the exact piecewise-linear model at any supported ISO-8601 timestamp
                (2011–2036). Same timestamp always produces the identical result.
              </p>

              <div className="mt-4 space-y-2">
                <label className="block text-[11px] font-mono text-[#555]">
                  Timestamp (ISO-8601 with offset)
                </label>
                <input
                  aria-label="Evaluation timestamp"
                  value={evalInput}
                  onChange={(e) => setEvalInput(e.target.value)}
                  className="w-full rounded-lg border border-black/[0.1] px-3 py-2 text-xs font-mono text-[#111] bg-white"
                />
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {[
                    { label: "2024 Mid-Year", val: "2024-07-01T00:00:00+05:30" },
                    { label: "2031 Mid-Year", val: "2031-07-01T00:00:00+05:30" },
                    { label: "2036 Horizon", val: "2036-10-01T00:00:00+05:30" },
                  ].map((preset) => (
                    <button
                      key={preset.label}
                      onClick={() => {
                        setEvalInput(preset.val);
                        setEvaluatedAt(preset.val);
                      }}
                      className="px-2 py-1 rounded border border-black/[0.08] text-[10px] font-mono text-[#444] hover:bg-black/5"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
                <button
                  onClick={() => setEvaluatedAt(evalInput)}
                  className="w-full mt-2 py-2 rounded-lg bg-[#111] text-white text-xs font-semibold hover:bg-[#222] transition-colors"
                >
                  Evaluate Timestamp
                </button>
              </div>

              {evalQuery.isFetching && (
                <p className="mt-4 text-xs text-[#666]">Evaluating model...</p>
              )}
              {evalQuery.error && (
                <div className="mt-4 p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800 flex items-start gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{(evalQuery.error as Error).message}</span>
                </div>
              )}
              {evalQuery.data && (
                <div className="mt-4 p-3.5 rounded-xl bg-black/[0.02] border border-black/[0.06] space-y-1.5 text-xs">
                  <div className="text-[10px] font-mono uppercase text-[#0891b2]">
                    {evalQuery.data.estimateClassification} · {evalQuery.data.interpolationStatus}
                  </div>
                  <div className="text-xl font-bold font-mono text-[#111] tabular-nums">
                    {evalQuery.data.estimatedPopulationRounded.toLocaleString("en-IN")}
                  </div>
                  <div className="text-[11px] font-mono text-[#555]">
                    Slope: {evalQuery.data.netChangePerDay >= 0 ? "+" : ""}
                    {evalQuery.data.netChangePerDay.toFixed(1)}/day
                  </div>
                  <div className="text-[10px] font-mono text-[#666]">
                    Bounds: {evalQuery.data.interval.startDate.slice(0, 10)} →{" "}
                    {evalQuery.data.interval.endDate.slice(0, 10)}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* All 36 Jurisdictions Table */}
        <div className="bg-white/85 border border-black/[0.06] rounded-2xl p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
            <div>
              <h3 className="text-base font-bold text-[#111] flex items-center gap-2">
                <Users className="h-4 w-4 text-[#0891b2]" />
                State & Union Territory Population Projections (36/36)
              </h3>
              <p className="text-xs text-[#666] mt-0.5">
                Click any jurisdiction to load its live counter, trajectory chart, and historical
                denominators.
              </p>
            </div>
            <label className="flex items-center gap-2 rounded-lg border border-black/[0.08] bg-white px-3 py-1.5">
              <Search className="h-3.5 w-3.5 text-[#888]" />
              <input
                aria-label="Filter jurisdictions"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter state or method..."
                className="text-xs outline-none bg-transparent text-[#111]"
              />
            </label>
          </div>

          <div className="overflow-x-auto max-h-96 overflow-y-auto border border-black/[0.06] rounded-xl">
            <table className="w-full text-left text-xs">
              <thead className="bg-black/[0.03] text-[10px] font-mono uppercase text-[#555] sticky top-0">
                <tr>
                  <th className="px-4 py-2.5">Jurisdiction</th>
                  <th className="px-4 py-2.5 text-right">Current Estimate</th>
                  <th className="px-4 py-2.5 text-right">Net Change / Day</th>
                  <th className="px-4 py-2.5 text-right">Annual Rate</th>
                  <th className="px-4 py-2.5">Methodological Qualification</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05]">
                {filteredJurisdictions.map((j) => (
                  <tr
                    key={j.jurisdictionId}
                    onClick={() => setSelectedScope(j.name)}
                    className={`cursor-pointer transition-colors hover:bg-[#0891b2]/[0.05] ${
                      selectedScope === j.name ? "bg-[#0891b2]/[0.08]" : ""
                    }`}
                  >
                    <td className="px-4 py-2.5 font-semibold text-[#111] capitalize">{j.name}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[#111]">
                      {j.estimatedPopulationRounded.toLocaleString("en-IN")}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[#555]">
                      {j.netChangePerDay >= 0 ? "+" : ""}
                      {Math.round(j.netChangePerDay).toLocaleString("en-IN")}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[#555]">
                      {j.annualizedGrowthPercent !== null
                        ? `${j.annualizedGrowthPercent.toFixed(2)}%`
                        : "—"}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-black/[0.04] text-[#444]"
                        title={j.coverageDescription}
                      >
                        {COVERAGE_BADGE_LABELS[j.coverageQualification] ?? j.coverageQualification}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Source Provenance & CADE Demographic Status */}
        {metadataQuery.data && (
          <div className="bg-white/85 border border-black/[0.06] rounded-2xl p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-bold text-[#111] flex items-center gap-2">
                <Database className="h-4 w-4 text-[#0891b2]" />
                Demographic Provenance, Models & CADE Synchronization
              </h3>
              <span className="text-[11px] font-mono text-[#555]">
                Revision: {metadataQuery.data.acceptedDemographicRevisionId}
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {metadataQuery.data.sources.map((src) => (
                <div
                  key={src.id}
                  className="p-4 rounded-xl bg-black/[0.02] border border-black/[0.05] text-xs space-y-1.5"
                >
                  <div className="font-bold text-[#111]">{src.title}</div>
                  <div className="text-[#555]">
                    {src.publisher} · Edition: <strong>{src.edition}</strong>
                  </div>
                  <div className="text-[11px] font-mono text-[#666]">
                    Published: {src.publicationDate ?? "Unknown"} · Retrieved:{" "}
                    {src.retrievedAt?.slice(0, 19) ?? "Unavailable"}
                  </div>
                  <div className="text-[10px] font-mono text-[#666] break-all">
                    SHA-256: {src.contentSha256}
                  </div>
                  <a
                    href={src.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-[#0891b2] hover:underline pt-1"
                  >
                    Official Source URL <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              ))}
            </div>

            <div className="p-4 rounded-xl bg-black/[0.02] border border-black/[0.05] text-xs flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <GitBranch className="h-4 w-4 text-[#0891b2]" />
                <span>
                  CADE Demographic Sync: <strong>{metadataQuery.data.synchronization.state}</strong>{" "}
                  · Cadence: {Math.round(metadataQuery.data.synchronization.cadenceSeconds / 86400)}{" "}
                  days · Auto-Publish:{" "}
                  {metadataQuery.data.synchronization.automaticPublicationEnabled
                    ? "Enabled"
                    : "Disabled (Owner Review Required)"}
                </span>
              </div>
              <span className="font-mono text-[11px] text-[#666]">
                Pending Reviews: {metadataQuery.data.synchronization.pendingDemographicReviewCount}
              </span>
            </div>

            <div className="text-[11px] text-[#666] space-y-1 pt-2 border-t border-black/[0.05]">
              {metadataQuery.data.limitations.map((lim) => (
                <p key={lim} className="flex items-start gap-1.5">
                  <Info className="h-3.5 w-3.5 text-[#0891b2] shrink-0 mt-0.5" />
                  <span>{lim}</span>
                </p>
              ))}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}

export const Route = createFileRoute("/population")({
  component: PopulationPage,
});
