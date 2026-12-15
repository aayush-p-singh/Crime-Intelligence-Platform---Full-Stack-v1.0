import { useEffect, useRef, useState } from "react";
import type { PopulationEstimate } from "./api";

export const COVERAGE_BADGE_LABELS: Record<string, string> = {
  "national-aggregate": "National Aggregate",
  "independent-cohort-projection": "Cohort Component",
  "residual-cohort-projection": "Cohort Residual",
  "grouped-cohort-prorated": "North-East Pro-Rata",
  "mathematical-exponential-projection": "Exponential Projection",
  "boundary-mapped-merged-ut": "Merged UT Mapping",
};

export function useReducedMotionPreference(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const handler = (event: MediaQueryListEvent) => setReduced(event.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);
  return reduced;
}

export function usePopulationClock(
  anchor: PopulationEstimate | undefined,
  options?: { live?: boolean },
) {
  const live = options?.live ?? true;
  const reducedMotion = useReducedMotionPreference();
  const [displayValue, setDisplayValue] = useState<number | null>(
    anchor ? anchor.estimatedPopulationRounded : null,
  );
  const [expired, setExpired] = useState(false);
  const anchorRef = useRef<{
    basePop: number;
    slope: number;
    perfStart: number;
    serverMs: number;
    validUntilMs: number;
  } | null>(null);

  useEffect(() => {
    if (!anchor) {
      anchorRef.current = null;
      setDisplayValue(null);
      setExpired(false);
      return;
    }
    const serverMs = Date.parse(anchor.serverTimestamp);
    const validUntilMs = Date.parse(anchor.validityBounds.validUntil);
    const perfStart = typeof performance !== "undefined" ? performance.now() : Date.now();
    anchorRef.current = {
      basePop: anchor.estimatedPopulation,
      slope: anchor.slopePerSecond,
      perfStart,
      serverMs: Number.isFinite(serverMs) ? serverMs : Date.now(),
      validUntilMs: Number.isFinite(validUntilMs) ? validUntilMs : Infinity,
    };
    setDisplayValue(anchor.estimatedPopulationRounded);
    setExpired(Number.isFinite(validUntilMs) && Date.now() > validUntilMs);
  }, [anchor]);

  useEffect(() => {
    if (!anchor || !live) return;

    const computeCurrent = () => {
      const state = anchorRef.current;
      if (!state) return;
      const nowPerf = typeof performance !== "undefined" ? performance.now() : Date.now();
      const elapsedSeconds = Math.max(0, (nowPerf - state.perfStart) / 1000);
      const effectiveServerNow = state.serverMs + elapsedSeconds * 1000;
      if (effectiveServerNow > state.validUntilMs) {
        setExpired(true);
        return;
      }
      const exact = state.basePop + state.slope * elapsedSeconds;
      setDisplayValue(Math.round(exact));
    };

    if (reducedMotion) {
      const intervalId = window.setInterval(() => {
        if (!document.hidden) computeCurrent();
      }, 5000);
      return () => window.clearInterval(intervalId);
    }

    let rafId = 0;
    let lastPaint = 0;
    const step = (timestamp: number) => {
      if (!document.hidden && timestamp - lastPaint >= 125) {
        lastPaint = timestamp;
        computeCurrent();
      }
      rafId = window.requestAnimationFrame(step);
    };
    rafId = window.requestAnimationFrame(step);

    const onVisibility = () => {
      if (!document.hidden) computeCurrent();
    };
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      window.cancelAnimationFrame(rafId);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [anchor, live, reducedMotion]);

  return { displayValue, expired, reducedMotion };
}
