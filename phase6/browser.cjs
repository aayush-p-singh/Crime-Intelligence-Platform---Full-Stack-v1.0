/* Read-only primary UI checks. Fake outages are intercepted only inside this browser. */
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = path.resolve(__dirname, '..');
const output = path.join(root, '.recovery-local/phase6/browser');
fs.mkdirSync(output, { recursive: true });

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.BROWSER_EXECUTABLE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  context.setDefaultTimeout(45000);
  await context.route('**/*', route => /^(http:\/\/(127\.0\.0\.1|localhost):|data:|blob:)/.test(route.request().url()) ? route.continue() : route.abort());
  await context.addInitScript(() => sessionStorage.setItem('loginPromptDismissed', 'true'));
  const page = await context.newPage();
  const errors = [], results = [];
  page.on('pageerror', error => errors.push(error.message));
  const check = async (name, fn) => { await fn(); results.push({ name, passed: true }); };
  let metadata;
  await check('sanitized synchronization metadata on actual primary', async () => {
    const response = await context.request.get('http://127.0.0.1:5000/api/data/metadata');
    assert.equal(response.status(), 200); metadata = await response.json();
    assert.equal(metadata.latestAcceptedYear, 2024);
    assert.ok(metadata.synchronization.lastSuccessfulSourceCheck);
    assert.equal(metadata.synchronization.automaticPublicationEnabled, false);
    const text = JSON.stringify(metadata.synchronization);
    assert.equal(/\.recovery-local|password|access_token|approval|stack|C:\\Users/.test(text), false);
  });
  await check('actual accepted primary remains 2024 with historical selection', async () => {
    await page.goto('http://127.0.0.1:5173/dashboard');
    await page.getByText('5,885,867', { exact: true }).first().waitFor();
    await page.getByLabel('Reporting year', { exact: true }).selectOption('2022');
    await page.getByText('5,824,946', { exact: true }).first().waitFor();
    await page.getByLabel('Reporting year', { exact: true }).selectOption('latest');
    await page.getByText('5,885,867', { exact: true }).first().waitFor();
  });
  await check('source panel shows CADE check, publication, schedule and review state', async () => {
    await page.getByText('Sources, freshness and comparison limits', { exact: true }).click();
    for (const text of [/CADE:/, /Last source check:/, /Last local data publication:/, /Next check:/, /Pending reviews:/]) await page.getByText(text).first().waitFor();
    await page.screenshot({ path: path.join(output, 'primary-cade.png'), fullPage: true });
  });
  await check('source outage warning preserves accepted statistics', async () => {
    await page.route('**/api/data/metadata', async route => {
      const response = await route.fetch(); const packet = await response.json();
      packet.synchronization.lastFailureClassification = 'source-unavailable';
      packet.synchronization.state = 'source-unavailable';
      await route.fulfill({ response, json: packet });
    });
    await page.reload(); await page.getByText('Sources, freshness and comparison limits', { exact: true }).click();
    await page.getByText(/Source synchronization warning: source-unavailable/).waitFor();
    await page.getByText('5,885,867', { exact: true }).first().waitFor();
    await page.unroute('**/api/data/metadata');
  });
  await check('mobile freshness panel retains existing visual layout', async () => {
    await page.setViewportSize({ width: 390, height: 844 }); await page.reload();
    await page.getByText('Sources, freshness and comparison limits', { exact: true }).click();
    await page.getByText(/CADE:/).first().waitFor();
    await page.screenshot({ path: path.join(output, 'mobile-cade.png'), fullPage: true });
  });
  await check('administrative authorization remains closed to public requests', async () => {
    assert.equal((await context.request.post('http://127.0.0.1:5000/api/officer', { data: { message: 'latest data' } })).status(), 401);
    assert.equal((await context.request.post('http://127.0.0.1:5000/api/cade/publish', { data: {} })).status(), 404);
  });
  await check('no browser runtime errors', async () => assert.deepEqual(errors, []));
  fs.writeFileSync(path.join(root, 'phase6/evidence/browser-cade.json'), JSON.stringify({ results, runtimeErrors: errors, actualOfficialReportingYear: 2024, sourceOutageUIInterceptOnly: true, noAuthenticationInjection: true }, null, 2) + '\n');
  await browser.close(); console.log(`${results.length} CADE browser checks passed`);
})().catch(error => { console.error(error); process.exit(1); });
