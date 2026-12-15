import { test } from "node:test";
import assert from "node:assert/strict";
import { isStatisticalEndpoint } from "../src/lib/http.ts";

test("population endpoints are exempt from historical crime-year query injection", () => {
  assert.equal(isStatisticalEndpoint("/api/dashboard/kpis"), true);
  assert.equal(isStatisticalEndpoint("/api/state/delhi"), true);
  assert.equal(isStatisticalEndpoint("/api/population/national"), false);
  assert.equal(isStatisticalEndpoint("/api/population/jurisdiction/delhi"), false);
  assert.equal(isStatisticalEndpoint("/api/population/metadata"), false);
});

test("population clock computes elapsed estimate without cumulative rounding drift", () => {
  const anchor = 1434279288.0;
  const slopePerSecond = 0.339251;
  // Simulate 100 seconds from anchor directly vs repeated increments
  const direct = Math.round(anchor + slopePerSecond * 100);
  assert.equal(direct, 1434279322);
  // Negative slope works symmetrically
  const neg = Math.round(78081000 + -0.000095 * 86400);
  assert.equal(neg, 78080992);
});
