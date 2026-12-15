import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "../components/AppShell";
import { api } from "../lib/api";
import { formatMetric } from "../lib/metrics";
import { buildHistoricalReport } from "../lib/report";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from "recharts";
import { Scale, Activity, Users, ShieldAlert, Crosshair, AlertCircle, Loader2 } from "lucide-react";

// --- Theme Constants ---
const COLORS = {
  state1: "#8daed1",
  state2: "#b6bdc9",
  text: "#b6bdc9",
  grid: "#2a2e36",
};

// --- Reusable Component ---
function ComparisonCard({
  label,
  value1,
  value2,
  prefix = "",
  suffix = "",
}: {
  label: string;
  value1: number | null;
  value2: number | null;
  prefix?: string;
  suffix?: string;
}) {
  const diff = value1 !== null && value2 !== null ? value1 - value2 : null;
  const is1Higher = value1 !== null && value2 !== null && value1 > value2;
  const is2Higher = value1 !== null && value2 !== null && value2 > value1;

  return (
    <div className="bg-black/[0.02] backdrop-blur-md border border-black/[0.06] rounded-xl p-4 flex flex-col justify-between">
      <h4 className="text-sm font-semibold text-[#666] mb-4">{label}</h4>
      <div className="flex justify-between items-end gap-2">
        <div className="flex flex-col min-w-0 flex-1">
          <span
            className={`text-sm font-bold tracking-tight tabular-nums break-words ${is1Higher ? "text-[#0891b2]" : "text-[#444]"}`}
          >
            {prefix}
            {formatMetric(value1, 1)}
            {suffix}
          </span>
          <span className="text-xs text-[#888] truncate">State 1</span>
        </div>

        {diff !== null && diff !== 0 && (
          <div className="flex flex-col items-center justify-center px-1 shrink-0">
            <span className="text-[10px] sm:text-xs font-mono text-[#666] whitespace-nowrap">
              Δ {Math.abs(diff).toLocaleString()}
              {suffix === "%" ? " pp" : suffix}
            </span>
            <div className="h-px w-8 sm:w-12 bg-slate-600 my-1"></div>
          </div>
        )}

        <div className="flex flex-col text-right min-w-0 flex-1">
          <span
            className={`text-sm font-bold tracking-tight tabular-nums break-words ${is2Higher ? "text-purple-400" : "text-[#444]"}`}
          >
            {prefix}
            {formatMetric(value2, 1)}
            {suffix}
          </span>
          <span className="text-xs text-[#888] truncate">State 2</span>
        </div>
      </div>
    </div>
  );
}

// --- Main Route Component ---
function StateComparisonComponent() {
  const [state1, setState1] = useState<string>("");
  const [state2, setState2] = useState<string>("");

  // Fetch the list of available states
  const { data: stateList, isLoading: isListLoading } = useQuery({
    queryKey: ["states-list"],
    queryFn: api.getStates,
  });

  // Fetch comparison data if both states are selected
  const canCompare = Boolean(state1 && state2 && state1 !== state2);

  const {
    data: compData,
    isLoading: isCompLoading,
    error: compError,
  } = useQuery({
    queryKey: ["compare", state1, state2],
    queryFn: () => api.compareStates(state1, state2),
    enabled: canCompare,
  });

  // Safely check if we have exactly 2 records returned from the array
  const hasValidData = Array.isArray(compData) && compData.length === 2;

  // Transform data for Recharts
  const barChartData = hasValidData
    ? [
        { name: "Crime Rate", [state1]: compData[0].crimeRate, [state2]: compData[1].crimeRate },
        {
          name: "Chargesheet %",
          [state1]: compData[0].chargesheetRate,
          [state2]: compData[1].chargesheetRate,
        },
      ]
    : [];

  const historicalData = hasValidData
    ? compData[0].history.flatMap((row) => {
        const point = {
          year: String(row.year),
          [state1]: row.value,
          [state2]: compData[1].history.find((h) => h.year === row.year)?.value ?? null,
        };
        return row.year === 2024
          ? [{ year: "Classification change", [state1]: null, [state2]: null }, point]
          : [point];
      })
    : [];
  const [reportError, setReportError] = useState<string | null>(null);
  const exportComparison = async () => {
    try {
      setReportError(null);
      buildHistoricalReport(await api.getReport([state1, state2])).save(
        "CrimeIntel_Historical_Comparison.pdf",
      );
    } catch {
      setReportError("Report unavailable; comparison evidence could not be verified.");
    }
  };

  return (
    <AppShell
      title="State Comparison"
      subtitle="Selected-year registered-crime comparison; IPC/BNS transition limits historical comparability."
    >
      <div className="p-6 md:p-8 space-y-8 animate-in fade-in duration-500 max-w-7xl mx-auto">
        {/* Selection Bar */}
        <div className="bg-white/80 backdrop-blur-sm border border-black/[0.06] rounded-xl p-6 shadow-lg flex flex-col md:flex-row gap-6 items-center">
          <div className="flex-1 w-full">
            <label className="block text-sm font-medium text-[#0891b2] mb-2">
              Primary Target (State 1)
            </label>
            <select
              className="w-full bg-[#f5f5f5] border border-black/[0.06] rounded-lg p-3 text-[#111] focus:ring-2 focus:ring-blue-500 outline-none"
              value={state1}
              onChange={(e) => setState1(e.target.value)}
              disabled={isListLoading}
            >
              <option value="">Select State...</option>
              {stateList?.map((s) => (
                <option key={s} value={s} disabled={s === state2}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center justify-center pt-6">
            <div className="p-3 bg-black/[0.02] rounded-full border border-black/[0.06]">
              <Scale className="h-6 w-6 text-[#666]" />
            </div>
          </div>

          <div className="flex-1 w-full">
            <label className="block text-sm font-medium text-purple-400 mb-2">
              Secondary Target (State 2)
            </label>
            <select
              className="w-full bg-[#f5f5f5] border border-black/[0.06] rounded-lg p-3 text-[#111] focus:ring-2 focus:ring-purple-500 outline-none"
              value={state2}
              onChange={(e) => setState2(e.target.value)}
              disabled={isListLoading}
            >
              <option value="">Select State...</option>
              {stateList?.map((s) => (
                <option key={s} value={s} disabled={s === state1}>
                  {s}
                </option>
              ))}
            </select>
          </div>
        </div>

        {reportError && (
          <p role="alert" className="text-sm text-red-600">
            {reportError}
          </p>
        )}
        {hasValidData && (
          <button
            onClick={exportComparison}
            className="rounded-lg border border-black/[0.06] px-4 py-2 text-sm"
          >
            Export Historical Comparison
          </button>
        )}
        <p className="text-xs text-[#666]">
          Selected-year sources and comparison limits are available above and in exports.
          Experimental labels are not validated future risk.
        </p>
        {/* Dynamic Content Area */}
        {!canCompare ? (
          <div className="flex flex-col items-center justify-center py-24 opacity-50 bg-black/[0.02] rounded-xl border border-black/[0.04] border-dashed">
            <Crosshair className="h-16 w-16 text-[#666] mb-4" />
            <h3 className="text-xl font-bold text-[#111] mb-2">Awaiting Parameters</h3>
            <p className="text-sm text-[#666]">
              Select two distinct states above to initiate comparison protocols.
            </p>
          </div>
        ) : isCompLoading ? (
          <div className="flex flex-col items-center justify-center py-24">
            <Loader2 className="h-10 w-10 text-blue-500 animate-spin mb-4" />
            <p className="text-[#444]">Correlating intelligence records...</p>
          </div>
        ) : compError ? (
          <div className="flex flex-col items-center justify-center py-24 text-red-600">
            <AlertCircle className="h-10 w-10 mb-4" />
            <p>Error retrieving comparison data.</p>
          </div>
        ) : hasValidData ? (
          <div className="space-y-8 animate-in slide-in-from-bottom-4 duration-500">
            {/* KPI Matchups */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              <ComparisonCard
                label="Total Incidents"
                value1={compData[0].totalCrime}
                value2={compData[1].totalCrime}
              />
              <ComparisonCard
                label="Crime Rate"
                value1={compData[0].crimeRate}
                value2={compData[1].crimeRate}
              />
              <ComparisonCard
                label="Crimes Against Women"
                value1={compData[0].womenCrime}
                value2={compData[1].womenCrime}
              />
              <ComparisonCard
                label="Chargesheet Rate"
                value1={compData[0].chargesheetRate}
                value2={compData[1].chargesheetRate}
                suffix="%"
              />
            </div>

            {/* AI Risk Assessment Badges */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="bg-blue-900/20 border border-blue-500/30 rounded-xl p-6 flex justify-between items-center">
                <div>
                  <h4 className="text-[#0891b2] font-bold mb-1">
                    {compData[0].name} Experimental Label
                  </h4>
                  <p className="text-sm text-[#666]">
                    Legacy Random Forest - historical 2020-2022 assumptions
                  </p>
                </div>
                <span className="px-4 py-2 rounded font-bold uppercase tracking-wider border border-black/[0.08] bg-black/[0.02] text-[#111]">
                  {compData[0].risk || "Data unavailable"}
                </span>
              </div>
              <div className="bg-purple-900/20 border border-purple-500/30 rounded-xl p-6 flex justify-between items-center">
                <div>
                  <h4 className="text-purple-400 font-bold mb-1">
                    {compData[1].name} Experimental Label
                  </h4>
                  <p className="text-sm text-[#666]">
                    Legacy Random Forest - historical 2020-2022 assumptions
                  </p>
                </div>
                <span className="px-4 py-2 rounded font-bold uppercase tracking-wider border border-black/[0.08] bg-black/[0.02] text-[#111]">
                  {compData[1].risk || "Data unavailable"}
                </span>
              </div>
            </div>

            {/* Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Comparative Bar Chart */}
              <div className="bg-white/80 backdrop-blur border border-black/[0.06] rounded-xl p-6 h-[400px] flex flex-col">
                <h3 className="text-lg font-semibold text-[#111] mb-6">Metric Analysis</h3>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={barChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke={COLORS.grid} vertical={false} />
                    <XAxis dataKey="name" stroke={COLORS.text} />
                    <YAxis stroke={COLORS.text} />
                    <Tooltip
                      cursor={{ fill: "#334155", opacity: 0.4 }}
                      contentStyle={{ backgroundColor: "#1e293b", borderColor: "#334155" }}
                    />
                    <Legend wrapperStyle={{ paddingTop: "20px" }} />
                    <Bar dataKey={state1} fill={COLORS.state1} radius={[4, 4, 0, 0]} />
                    <Bar dataKey={state2} fill={COLORS.state2} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* Multi-vector Radar Chart */}
              <div className="bg-white/80 backdrop-blur border border-black/[0.06] rounded-xl p-6 h-[400px] flex flex-col">
                <h3 className="text-lg font-semibold text-[#111] mb-2">
                  Registered Crime History (classification break shown)
                </h3>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={historicalData}>
                    <CartesianGrid stroke={COLORS.grid} />
                    <XAxis dataKey="year" stroke={COLORS.text} />
                    <YAxis stroke={COLORS.text} />
                    <Tooltip />
                    <Legend />
                    <Line dataKey={state1} stroke={COLORS.state1} connectNulls={false} />
                    <Line dataKey={state2} stroke={COLORS.state2} connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}

export const Route = createFileRoute("/state-comparison")({
  component: StateComparisonComponent,
});
