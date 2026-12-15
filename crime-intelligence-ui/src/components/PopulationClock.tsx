import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Activity, ArrowUpRight, Info, RefreshCw, Users } from "lucide-react";
import { api } from "../lib/api";
import { COVERAGE_BADGE_LABELS, usePopulationClock } from "../lib/populationClock";

export function PopulationClockCard({
  scope = "national",
  source,
  compact = false,
  showLink = true,
}: {
  scope?: string;
  source?: string;
  compact?: boolean;
  showLink?: boolean;
}) {
  const isNational = scope === "national" || scope === "india" || scope === "All";
  const query = useQuery({
    queryKey: [
      "population-clock",
      isNational ? "national" : scope,
      source ?? (isNational ? "un-wpp-2024-medium" : "mohfw-ncp-2020"),
    ],
    queryFn: () =>
      isNational ? api.getNationalPopulation(source) : api.getJurisdictionPopulation(scope),
    refetchInterval: 60000,
    staleTime: 30000,
    retry: 1,
  });

  const data = query.data;
  const { displayValue, expired, reducedMotion } = usePopulationClock(data, { live: true });

  if (query.isLoading) {
    return (
      <div className="bg-white/80 backdrop-blur-sm border border-black/[0.06] rounded-xl p-5 shadow-sm">
        <div className="flex items-center gap-2 text-xs font-mono text-[#666]">
          <Users className="h-4 w-4 text-[#0891b2]" />
          <span>Loading demographic projection model...</span>
        </div>
      </div>
    );
  }

  if (query.error || !data) {
    return (
      <div
        role="status"
        className="bg-white/80 backdrop-blur-sm border border-amber-500/30 rounded-xl p-5 shadow-sm"
      >
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="text-[11px] font-mono uppercase tracking-wider text-amber-700 font-semibold">
              Population Clock Unavailable
            </p>
            <p className="text-xs text-[#666] mt-1">
              Authoritative demographic model anchor could not be verified; no synthetic figure is
              displayed.
            </p>
          </div>
          <button
            onClick={() => void query.refetch()}
            className="px-3 py-1.5 rounded-lg border border-black/[0.08] text-xs font-medium text-[#333] hover:bg-black/5 flex items-center gap-1.5"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Retry
          </button>
        </div>
      </div>
    );
  }

  const qualLabel = COVERAGE_BADGE_LABELS[data.coverageQualification] ?? data.coverageQualification;
  const formattedPop = displayValue !== null ? displayValue.toLocaleString("en-IN") : "Unavailable";
  const sign = data.netChangePerDay >= 0 ? "+" : "";

  return (
    <div
      data-testid="population-clock-card"
      className={`bg-white/85 backdrop-blur-sm border border-black/[0.06] rounded-2xl shadow-sm relative overflow-hidden ${compact ? "p-4" : "p-6"}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex h-2 w-2 rounded-full bg-[#138808]" />
            <span className="text-[10px] font-mono font-semibold uppercase tracking-[0.16em] text-[#555]">
              {isNational
                ? "India Estimated Population Clock"
                : `${data.jurisdictionName.toUpperCase()} · Estimated Population`}
            </span>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#0891b2]/10 text-[#0891b2] border border-[#0891b2]/20">
              {qualLabel}
            </span>
          </div>

          <div
            data-testid="population-clock-value"
            className={`${compact ? "text-2xl mt-2" : "text-3xl md:text-4xl mt-3"} font-bold font-mono tracking-tight text-[#111] tabular-nums`}
          >
            {formattedPop}
          </div>

          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs font-mono text-[#555]">
            <span>
              Net model change:{" "}
              <strong className="text-[#111]">
                {sign}
                {Math.round(data.netChangePerDay).toLocaleString("en-IN")}/day
              </strong>{" "}
              ({sign}
              {data.slopePerSecond.toFixed(4)}/sec)
            </span>
            <span>
              Interval: {data.interval.startDate.slice(0, 10)} →{" "}
              {data.interval.endDate.slice(0, 10)}
            </span>
          </div>
        </div>

        <div className="flex flex-col items-end gap-2">
          <span
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-black/[0.03] border border-black/[0.06] text-[10px] font-mono text-[#555]"
            title={data.uncertaintyDisclosure}
          >
            <Activity className="h-3 w-3 text-[#0891b2]" />
            {expired
              ? "Horizon Expired"
              : reducedMotion
                ? "Model Estimate (Reduced Motion)"
                : "Model Estimate · Not Live Census"}
          </span>
          {showLink && (
            <Link
              to="/population"
              className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#0891b2] hover:underline"
            >
              Open Population Engine <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>

      {!compact && (
        <div className="mt-4 pt-3 border-t border-black/[0.06] flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#666]">
          <span className="inline-flex items-center gap-1.5">
            <Info className="h-3.5 w-3.5 text-[#0891b2]" />
            <span>
              Source: <strong>{data.sourceSeries}</strong> ({data.sourceEdition}) · {data.modelName}{" "}
              · Timestamp: {data.estimationTimestamp} · Classification:{" "}
              <code className="text-[10px]">{data.estimateClassification}</code> · Independent of
              selected crime reporting year.
            </span>
          </span>
          {data.comparisonSeries && (
            <span className="font-mono text-[10px] text-[#555]">
              {data.comparisonSeries.sourceSeries} comparison:{" "}
              {data.comparisonSeries.estimatedPopulationRounded.toLocaleString("en-IN")}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
