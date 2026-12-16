import { test } from "node:test";
import assert from "node:assert/strict";
import { forecastLabel, type ForecastAvailability } from "../src/lib/forecast.ts";

test("ineligible forecast never shows an attached numerical value", () => {
  assert.equal(
    forecastLabel({ availability: "unavailable", pointEstimate: 123 } as ForecastAvailability),
    "No eligible forecast",
  );
});
test("eligible forecast is explicitly a model output including zero", () => {
  assert.equal(
    forecastLabel({ availability: "available", pointEstimate: 0 } as ForecastAvailability),
    "0 model forecast",
  );
});
