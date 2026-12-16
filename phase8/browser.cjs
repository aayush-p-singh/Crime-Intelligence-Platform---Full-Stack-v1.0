/* Actual read-only primary; UI-only eligible/error fixtures are explicitly identified. */
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = path.resolve(__dirname, '..');
const out = path.join(root, '.recovery-local/phase8/browser');
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.BROWSER_EXECUTABLE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  context.setDefaultTimeout(45000);
  await context.route('**/*', route => /^(http:\/\/(127\.0\.0\.1|localhost):|data:|blob:)/.test(route.request().url()) ? route.continue() : route.abort());
  await context.addInitScript(() => sessionStorage.setItem('loginPromptDismissed', 'true'));
  const page = await context.newPage();const results = [], errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const check = async (name, fn) => { await fn(); results.push({ name, passed: true }); };
  let actual;
  await check('actual next reporting period is 2025; no approved number or uncertainty fabricated', async () => {
    const response = await context.request.get('http://127.0.0.1:5000/api/forecasts/availability');
    assert.equal(response.status(), 200);actual = await response.json();
    assert.equal(actual.targetPeriod, 2025);assert.equal(actual.pointEstimate, null);
    assert.equal(actual.availability, 'unavailable');assert.equal(actual.uncertainty.available, false);
    assert.equal(actual.historicalCoverage.at(-1).value, 5885867);
    assert.equal((await context.request.get('http://127.0.0.1:5000/api/forecasts/availability?targetYear=2026')).status(), 400);
  });
  await check('dashboard shows evidence-backed empty state and definition-separated history', async () => {
    await page.goto('http://127.0.0.1:5173/dashboard');
    await page.getByTestId('forecast-availability').filter({ hasText: /No eligible forecast/ }).waitFor();
    await page.getByText('Separate definitions are listed without a connecting trend line.', { exact: false }).waitFor();
    assert.equal(await page.getByTestId('forecast-point').count(), 0);
  });
  await check('historical reporting-year selector does not relabel forecast horizon', async () => {
    await page.getByLabel('Reporting year', { exact: true }).selectOption('2022');
    await page.getByText('5,824,946', { exact: true }).first().waitFor();
    await page.getByTestId('forecast-availability').filter({ hasText: /2025/ }).waitFor();
    await page.getByLabel('Reporting year', { exact: true }).selectOption('latest');
    await page.getByText('5,885,867', { exact: true }).first().waitFor();
  });
  await check('cyber task and jurisdiction scope retain missing-forecast status', async () => {
    await page.getByLabel('Forecast metric').selectOption('cyber');
    const panel = page.getByRole('region', { name: 'Aggregate forecasting evidence' });
    await panel.getByText('1,01,928', { exact: true }).waitFor();
    const selector = page.locator('select').filter({ has: page.locator('option[value="delhi"]') });
    await selector.first().selectOption('delhi');
    await page.getByTestId('forecast-availability').filter({ hasText: /No eligible forecast/ }).waitFor();
    await panel.getByText('Backtesting and limitations').click();
    await panel.getByText(/Retrospective chronological evaluation/).waitFor();
    await page.screenshot({ path: path.join(out, 'forecast-evidence.png'), fullPage: true });
  });
  await check('UI-only simulated eligible result is marked separately from observations', async () => {
    await page.route('**/api/forecasts/availability?*', route => route.fulfill({ json: { ...actual, availability: 'available', pointEstimate: 42, method: 'software-fixture-only', trainingCutoff: 2024, modelId: 'browser-fixture', reasons: [] } }));
    await page.reload();await page.getByTestId('forecast-point').filter({ hasText: /42/ }).waitFor();
    await page.getByTestId('forecast-point').filter({ hasText: /Separate from official observed totals/ }).waitFor();
    await page.unroute('**/api/forecasts/availability?*');
  });
  await check('failed forecast API hides values and preserves official statistics', async () => {
    await page.route('**/api/forecasts/availability?*', route => route.fulfill({ status: 503, json: { error: { code: 'DATABASE_UNAVAILABLE', message: 'Unavailable' } } }));
    await page.reload();await page.getByRole('alert').filter({ hasText: /Forecast evidence unavailable/ }).waitFor();
    assert.equal(await page.getByTestId('forecast-point').count(), 0);
    await page.getByText('5,885,867', { exact: true }).first().waitFor();
    await page.unroute('**/api/forecasts/availability?*');
  });
  await check('mobile empty state recovers without browser runtime errors', async () => {
    await page.setViewportSize({ width: 390, height: 844 });await page.reload();
    await page.getByTestId('forecast-availability').filter({ hasText: /No eligible forecast/ }).waitFor();
    await page.screenshot({ path: path.join(out, 'forecast-mobile.png'), fullPage: true });assert.deepEqual(errors, []);
  });
  fs.writeFileSync(path.join(root, 'phase8/evidence/browser-tests.json'), JSON.stringify({ results, runtimeErrors: errors, actualScientificForecasts: 0, eligibleDisplayFixture: 'UI-only intercepted response, never a scientific result', externalRequestsBlocked: true }, null, 2)+'\n');
  await browser.close();console.log(results.length+' Phase 8 browser checks passed');
})().catch(error => {console.error(error);process.exit(1);});
