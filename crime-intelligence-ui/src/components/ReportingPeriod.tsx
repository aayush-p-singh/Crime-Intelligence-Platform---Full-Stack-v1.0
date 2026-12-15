import { useEffect, useState } from "react";
import { api } from "../lib/api";

export function ReportingPeriod() {
  const [metadata, setMetadata] = useState<Awaited<ReturnType<typeof api.getDataMetadata>>>();
  const [selected, setSelected] = useState("latest");
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    setSelected(localStorage.getItem("crime-intel:year") || "latest");
    api
      .getDataMetadata()
      .then((data) => {
        setMetadata(data);
        const stored = localStorage.getItem("crime-intel:year");
        if (
          stored &&
          (data.yearSelectionSupported === false || !data.availableYears.includes(Number(stored)))
        ) {
          localStorage.removeItem("crime-intel:year");
          setSelected("latest");
          window.location.reload();
        }
      })
      .catch(() => setFailed(true));
  }, []);
  return (
    <div className="text-[9px] text-[#666] font-mono mt-0.5 max-w-lg">
      <label>
        Reporting year{" "}
        <select
          aria-label="Reporting year"
          className="border border-black/10 rounded bg-white text-[#111]"
          value={selected}
          disabled={!metadata || metadata.yearSelectionSupported === false}
          onChange={(event) => {
            const value = event.target.value;
            if (value === "latest") localStorage.removeItem("crime-intel:year");
            else localStorage.setItem("crime-intel:year", value);
            window.location.reload();
          }}
        >
          <option value="latest">Latest ({metadata?.latestAcceptedYear ?? "…"})</option>
          {metadata?.availableYears.map((year) => (
            <option key={year} value={year}>
              {year}
            </option>
          ))}
        </select>
      </label>
      <span className="ml-2" title={metadata?.limitations.join(" ")}>
        Annual data ·{" "}
        {failed
          ? "Freshness unavailable"
          : (metadata?.sourceVerification ?? "Checking source coverage")}
      </span>
      {metadata && (
        <details className="relative mt-1">
          <summary className="cursor-pointer">Sources, freshness and comparison limits</summary>
          <div className="absolute z-50 max-h-64 overflow-auto w-80 bg-white border border-black/10 rounded p-3 shadow-sm">
            <p>
              Latest accepted reporting year: {metadata.latestAcceptedYear}. Annual observations,
              not live crime.
            </p>
            <p>Publication date: {metadata.publicationDate ?? "Unavailable"}</p>
            <p>Ingested: {metadata.ingestedAt ?? "Unavailable"}</p>
            {metadata.synchronization && (
              <div className="mt-2">
                <p>CADE: {metadata.synchronization.state.replaceAll("-", " ")}</p>
                <p>Worker: {metadata.synchronization.workerStatus}</p>
                <p>
                  Last source check:{" "}
                  {metadata.synchronization.lastSuccessfulSourceCheck ?? "Not yet checked"}
                </p>
                <p>
                  Last local data publication:{" "}
                  {metadata.synchronization.lastAcceptedPublication ??
                    "None; accepted baseline retained"}
                </p>
                <p>
                  Next check: {metadata.synchronization.nextScheduledCheck ?? "Scheduling disabled"}
                </p>
                <p>Pending reviews: {metadata.synchronization.pendingReviewCount}</p>
                {metadata.synchronization.lastFailureClassification && (
                  <p>
                    Source synchronization warning:{" "}
                    {metadata.synchronization.lastFailureClassification}. Last accepted annual data
                    remains selected.
                  </p>
                )}
              </div>
            )}
            {metadata.sources.map((source, i) => (
              <p key={i} className="mt-2">
                {source.url ? (
                  <a className="text-[#0891b2]" href={source.url} target="_blank" rel="noreferrer">
                    {source.title}
                  </a>
                ) : (
                  source.title
                )}
                <br />
                Retrieved: {source.retrievedAt ?? "Unavailable"}
              </p>
            ))}
            {metadata.limitations.map((text) => (
              <p key={text} className="mt-2">
                {text}
              </p>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}
