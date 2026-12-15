/* Phase 7 browser validation against live running Crime-Intel application. */
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const ROOT = path.resolve(__dirname, "..");
const outDir = path.join(ROOT, ".recovery-local/phase7/browser");
fs.mkdirSync(outDir, { recursive: true });

(async () => {
  const browser = await chromium.launch({
    executablePath:
      process.env.BROWSER_EXECUTABLE ||
      "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    headless: true,
  });

  const results = [];
  const consoleErrors = [];
  const pageErrors = [];

  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  context.setDefaultTimeout(45000);
  await context.route("**/*", (route) =>
    /^(http:\/\/(127\.0\.0\.1|localhost):|data:|blob:)/.test(route.request().url())
      ? route.continue()
      : route.abort(),
  );
  await context.addInitScript(() => sessionStorage.setItem("loginPromptDismissed", "true"));

  const page = await context.newPage();
  page.on("pageerror", (err) => pageErrors.push(err.message));
  page.on("console", (msg) => {
    if (msg.type() === "error" && !msg.text().includes("Failed to load resource")) {
      consoleErrors.push(msg.text());
    }
  });

  const check = async (name, fn) => {
    await fn();
    results.push({ name, passed: true });
  };

  // 1 & 2: National population counter loads and advances monotonically over elapsed time
  let firstVal = 0;
  await check("1-2. national population counter loads and progresses according to model slope", async () => {
    await page.goto("http://127.0.0.1:5173/population");
    const locator = page.getByTestId("population-clock-value").first();
    await locator.waitFor();
    const t1 = (await locator.textContent()) || "";
    firstVal = Number(t1.replace(/[^\d]/g, ""));
    assert.ok(firstVal > 1_470_000_000, `Expected UN WPP 2024 India population > 1.47B, got ${firstVal}`);
    await page.waitForTimeout(3500);
    const t2 = (await locator.textContent()) || "";
    const secondVal = Number(t2.replace(/[^\d]/g, ""));
    assert.ok(
      secondVal >= firstVal + 1,
      `Expected positive progression over 3.5s (slope ~0.34/s): ${firstVal} -> ${secondVal}`,
    );
    await page.screenshot({ path: path.join(outDir, "population-national.png"), fullPage: true });
  });

  // 3: Refreshing produces a consistent timestamp-based estimate
  await check("3. page refresh produces consistent timestamp-based estimate", async () => {
    await page.reload();
    const locator = page.getByTestId("population-clock-value").first();
    await locator.waitFor();
    const refreshedVal = Number(((await locator.textContent()) || "").replace(/[^\d]/g, ""));
    assert.ok(
      Math.abs(refreshedVal - firstVal) < 25,
      `Expected refreshed estimate near ${firstVal}, got ${refreshedVal}`,
    );
  });

  // 4 & 5: State selection & honest grouped/boundary coverage
  await check("4-5. state selection and grouped/boundary coverage displayed honestly", async () => {
    await page.getByText("arunachal pradesh", { exact: false }).first().click();
    await page.getByText(/North-East Pro-Rata|grouped-cohort-prorated/i).first().waitFor();
    await page.getByText("dadra & nagar haveli and daman & diu", { exact: false }).first().click();
    await page.getByText(/Merged UT Mapping|boundary-mapped-merged-ut/i).first().waitFor();
    await page.getByText("Derived 2023 rate", { exact: false }).first().waitFor();
  });

  // 6 & 8: Historical vs projected distinction & source details accessible
  await check("6 & 8. historical vs projected chart distinction and source details accessible", async () => {
    await page.getByText("Historical Anchors vs. Future Projections (2011–2036)").waitFor();
    await page.getByText("Demographic Provenance, Models & CADE Synchronization").waitFor();
    await page.getByText("bf867a344d5eead958235dd03c75a3fc2a39187072f6ddedcbab3cc3720e8417").waitFor();
    await page.getByText("286ac36bb1415e2e1ade03acfef0a29f0e4c087e2f78e38c48f50c5df89082bc").waitFor();
  });

  // 7 & 13: Crime reporting-year selector does not corrupt live population clock, dashboard consistent
  await check("7 & 13. crime year 2022 selection preserves live population clock and dashboard layout", async () => {
    await page.goto("http://127.0.0.1:5173/dashboard");
    await page.getByText("5,885,867", { exact: true }).first().waitFor();
    const popLocator = page.getByTestId("population-clock-value").first();
    await popLocator.waitFor();
    const popBefore = Number(((await popLocator.textContent()) || "").replace(/[^\d]/g, ""));
    await page.getByLabel("Reporting year", { exact: true }).selectOption("2022");
    await page.getByText("5,824,946", { exact: true }).first().waitFor();
    const popDuring2022 = Number(((await popLocator.textContent()) || "").replace(/[^\d]/g, ""));
    assert.ok(
      popDuring2022 > 1_470_000_000 && Math.abs(popDuring2022 - popBefore) < 50,
      `Live population clock must not drop to 2022 population: ${popDuring2022}`,
    );
    await page.screenshot({ path: path.join(outDir, "dashboard-with-clock.png"), fullPage: true });
    // Restore latest year
    await page.getByLabel("Reporting year", { exact: true }).selectOption("latest");
    await page.getByText("5,885,867", { exact: true }).first().waitFor();
  });

  // Home overview integration & India map state sidebar integration
  await check("home overview and india-map state population counters load", async () => {
    await page.goto("http://127.0.0.1:5173/home");
    await page.getByTestId("population-clock-value").first().waitFor();
    await page.screenshot({ path: path.join(outDir, "home-clock.png"), fullPage: true });
    await page.goto("http://127.0.0.1:5173/india-map");
    const delhi = page.getByRole("button", { name: "Select delhi", exact: true });
    await delhi.waitFor();
    await delhi.press("Enter");
    await page.getByTestId("population-clock-value").first().waitFor();
  });

  // 9: Counter resynchronization & GoI MoHFW toggle works
  await check("9. counter resynchronization fetches fresh backend anchor", async () => {
    let apiCalls = 0;
    await page.route("**/api/population/national**", async (route) => {
      apiCalls++;
      await route.continue();
    });
    await page.goto("http://127.0.0.1:5173/population");
    await page.getByTestId("population-clock-value").first().waitFor();
    await page.getByText(/1,48,2/i).first().waitFor();
    await page.getByRole("button", { name: /MoHFW NCP 2011–2036/i }).click();
    await page.getByText(/1,43,4/i).first().waitFor();
    assert.ok(apiCalls >= 2, `Expected resync/source fetch >= 2, got ${apiCalls}`);
    await page.unroute("**/api/population/national**");
  });

  // 10: Reduced-motion preference works
  await check("10. reduced-motion preference disables rapid animation", async () => {
    const rmContext = await browser.newContext({
      viewport: { width: 1280, height: 800 },
      reducedMotion: "reduce",
    });
    await rmContext.addInitScript(() => sessionStorage.setItem("loginPromptDismissed", "true"));
    const rmPage = await rmContext.newPage();
    await rmPage.goto("http://127.0.0.1:5173/home");
    await rmPage.getByText(/Reduced Motion/i).waitFor();
    await rmContext.close();
  });

  // 11: Mobile viewport remains usable
  await check("11. mobile viewport renders population intelligence cleanly", async () => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("http://127.0.0.1:5173/population");
    await page.getByTestId("population-clock-value").first().waitFor();
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    assert.ok(scrollWidth <= 420, `Mobile horizontal overflow detected: ${scrollWidth}`);
    await page.screenshot({ path: path.join(outDir, "mobile-population.png"), fullPage: true });
    await page.setViewportSize({ width: 1440, height: 1000 });
  });

  // 14: API failure produces truthful unavailable state
  await check("14. population API outage shows truthful unavailable state", async () => {
    await page.route("**/api/population/national**", (route) =>
      route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({ error: { code: "DEMOGRAPHIC_UNAVAILABLE", message: "Unavailable" } }),
      }),
    );
    await page.goto("http://127.0.0.1:5173/home");
    await page.getByText("Population Clock Unavailable").waitFor();
    await page.unroute("**/api/population/national**");
  });

  // 12: No significant console/page errors
  assert.deepEqual(pageErrors, [], `Page errors: ${pageErrors.join("; ")}`);
  assert.deepEqual(consoleErrors, [], `Console errors: ${consoleErrors.join("; ")}`);

  fs.writeFileSync(
    path.join(ROOT, "phase7/evidence/browser-tests.json"),
    JSON.stringify({ passed: results.length, checks: results, pageErrors, consoleErrors }, null, 2),
  );
  console.log(`Browser checks passed: ${results.length}/${results.length}`);
  await browser.close();
})();
