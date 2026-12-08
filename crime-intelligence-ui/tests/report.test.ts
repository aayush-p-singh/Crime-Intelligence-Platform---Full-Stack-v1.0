import { test } from "node:test";
import assert from "node:assert/strict";
import { buildHistoricalReport } from "../src/lib/report.ts";
test("PDF builder refuses incomplete coverage instead of exporting substitutes", () => {
  assert.throws(
    () =>
      buildHistoricalReport({
        schemaVersion: 1,
        states: [{}],
        metrics: { totalCrime: null, coverage: { complete: false } },
      } as never),
    /incomplete/,
  );
  assert.throws(
    () =>
      buildHistoricalReport({
        schemaVersion: 1,
        states: [],
        metrics: { totalCrime: 0, coverage: { complete: true } },
      } as never),
    /incomplete/,
  );
});
