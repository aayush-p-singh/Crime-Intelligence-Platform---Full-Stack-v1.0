import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { forecastLabel } from "@/lib/forecast";

export function ForecastPanel({ scope }: { scope: string }) {
  const [target, setTarget] = useState("total");
  const query = useQuery({
    queryKey: ["forecast-availability", scope, target],
    queryFn: () => api.getForecast(target, scope === "All" ? "national" : scope),
    staleTime: 60000,
  });
  const data = query.data;
  return (
    <section
      className="bg-white border border-black/[0.06] rounded-xl p-6 mb-6"
      aria-label="Aggregate forecasting evidence"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <h2 className="text-lg font-semibold text-[#111]">Predictive Intelligence</h2>
        <select
          className="border rounded-lg px-3 py-2 text-sm bg-white"
          aria-label="Forecast metric"
          value={target}
          onChange={(e) => setTarget(e.target.value)}
        >
          <option value="total">Aggregate registered crimes</option>
          <option value="women">Crimes against women</option>
          <option value="cyber">Cybercrime</option>
          <option value="ipc-bns">IPC/BNS registered cases</option>
          <option value="sll">SLL registered cases</option>
        </select>
      </div>
      {query.isLoading ? (
        <p role="status">Loading evaluated forecasting evidence…</p>
      ) : query.error ? (
        <p role="alert">Forecast evidence unavailable. No forecast value is displayed.</p>
      ) : data ? (
        <>
          <p className="font-semibold text-[#0891b2]" data-testid="forecast-availability">
            {forecastLabel(data)} · reporting year {data.targetPeriod}
          </p>
          <p className="text-sm text-[#666] mt-2">
            Last observed year {data.lastObservedYear}. One annual step ahead; this is independent
            of the historical reporting-year selector and current calendar year.
          </p>
          <p className="text-sm mt-2">
            {data.availability === "available"
              ? `Model ${data.method}; training cutoff ${data.trainingCutoff}.`
              : "Too few comparable annual periods and temporal evaluation origins; the 2024 IPC/BNS transition has no validated successor regime."}
          </p>
          <p className="text-xs text-[#666] mt-2">
            Uncertainty: {data.uncertainty.reason ?? "See evaluated model metadata."} No predictive
            accuracy percentage is inferred from software tests.
          </p>
          <div className="overflow-x-auto mt-4">
            <table className="text-sm w-full text-left">
              <caption className="text-left text-xs text-[#666] mb-2">
                Observed registered cases only. Separate definitions are listed without a connecting
                trend line.
              </caption>
              <thead>
                <tr>
                  <th className="py-2">Observed period</th>
                  <th>Registered cases</th>
                  <th>Comparability</th>
                </tr>
              </thead>
              <tbody>
                {data.historicalCoverage.map((row) => (
                  <tr key={row.year} className="border-t border-black/[0.04]">
                    <td className="py-2">{row.year}</td>
                    <td>{row.value?.toLocaleString("en-IN") ?? "Unavailable"}</td>
                    <td>{row.comparability.replaceAll("-", " ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.pointEstimate !== null && data.availability === "available" && (
            <p
              className="mt-3 border border-dashed border-blue-400 p-3"
              data-testid="forecast-point"
            >
              Model forecast for {data.targetPeriod}: {data.pointEstimate.toLocaleString("en-IN")}.
              Separate from official observed totals.
            </p>
          )}
          <details className="mt-4 text-sm">
            <summary className="cursor-pointer">Backtesting and limitations</summary>
            <p className="text-xs break-all my-2">Crime revision: {data.crimeRevisionId}</p>
            <p className="text-xs mb-2">
              Retrospective chronological evaluation, not genuine point-in-time vintages. Methods
              use the same target within each definition; origin counts may differ by method.
              Backtest errors cover all 36 jurisdictions, rather than only the selected region.
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr>
                    <th>Method / cutoff</th>
                    <th>Origins</th>
                    <th>MAE (cases)</th>
                    <th>WAPE</th>
                  </tr>
                </thead>
                <tbody>
                  {data.baselineComparison
                    .filter((row) => row.metrics)
                    .map((row) => (
                      <tr key={`${row.categoryId}-${row.method}`}>
                        <td className="py-2">
                          {row.method.replaceAll("_", " ")} / {row.trainingCutoff}
                          <span className="block text-[#666]">
                            {row.categoryId.includes("official-")
                              ? "Official versioned definition"
                              : "Retained definition (unverified)"}
                          </span>
                        </td>
                        <td>{row.temporalOrigins}</td>
                        <td>{row.metrics?.mae.toFixed(1)}</td>
                        <td>
                          {row.metrics?.wape === null
                            ? "Undefined"
                            : `${((row.metrics?.wape ?? 0) * 100).toFixed(1)}%`}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
            <ul className="list-disc pl-5 mt-3">
              {data.limitations.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </details>
        </>
      ) : null}
    </section>
  );
}
