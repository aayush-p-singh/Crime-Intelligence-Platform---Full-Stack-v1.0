export function formatMetric(value: number | null | undefined, digits = 0): string {
  return typeof value === "number" && Number.isFinite(value)
    ? value.toLocaleString("en-US", { maximumFractionDigits: digits })
    : "Data unavailable";
}

export function completeSum(values: Array<number | null | undefined>): number | null {
  return values.length && values.every((v) => typeof v === "number" && Number.isFinite(v))
    ? values.reduce<number>((sum, v) => sum + (v as number), 0)
    : null;
}

export function historicalTrend(
  states: Array<{ crime2020: number | null; crime2021: number | null; crime2022: number | null }>,
) {
  return ([2020, 2021, 2022] as const).map((year) => ({
    name: String(year),
    value: completeSum(states.map((s) => s[`crime${year}`])),
  }));
}
