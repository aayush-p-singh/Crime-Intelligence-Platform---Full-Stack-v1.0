/* Real isolated temporal-test statistics. Only authentication transport is mocked. */
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'C:/Users/aayus/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const ROOT = path.resolve(__dirname, '..');
const output = path.join(ROOT, '.recovery-local/phase5');
const results = [], errors = [];

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.BROWSER_EXECUTABLE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true });
  context.setDefaultTimeout(45000);
  await context.route('**/*', route => /^(http:\/\/(127\.0\.0\.1|localhost):|data:|blob:)/.test(route.request().url()) ? route.continue() : route.abort());
  await context.addInitScript(() => sessionStorage.setItem('loginPromptDismissed', 'true'));
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  const get = async endpoint => { const r = await context.request.get('http://127.0.0.1:5001' + endpoint); assert.equal(r.status(), 200); return r.json(); };
  const check = async (name, fn) => { await fn(); results.push({ name, passed: true }); };
  const goto = async route => { await page.goto('http://127.0.0.1:5173/' + route); await page.waitForTimeout(1600); };
  const value = text => page.getByText(text, { exact: true }).first().waitFor();
  const regions = () => page.locator('select').filter({ has: page.locator('option[value="delhi"]') });
  const download = async (name, button) => { const pending = page.waitForEvent('download'); await button.click(); const d = await pending; await d.saveAs(path.join(output, name + '.pdf')); };
  await check('readiness, dynamic years and latest accepted period', async () => {
    assert.equal((await context.request.get('http://127.0.0.1:5001/health/ready')).status(), 200);
    const m = await get('/api/data/metadata'); assert.deepEqual(m.availableYears, [2020, 2021, 2022, 2023, 2024]); assert.equal(m.latestAcceptedYear, 2024);
    assert.equal(JSON.stringify(m).includes('.recovery-local'), false);
  });
  await check('public home displays selected latest total', async () => { await goto('home'); await page.getByText('58,85,867', { exact: true }).first().waitFor(); });
  await check('latest national dashboard and women cases match official tables', async () => { await goto('dashboard'); await value('5,885,867'); await value('441,534'); await page.screenshot({ path: path.join(output, 'dashboard-latest.png'), fullPage: true }); });
  await check('national PDF export', () => download('national', page.getByRole('button', { name: 'Export Briefing', exact: true })));
  await check('historical 2022 remains selectable', async () => { await page.getByLabel('Reporting year', { exact: true }).selectOption('2022'); await value('5,824,946'); await value('445,256'); });
  await check('2023 intermediate year and missing denominator are truthful', async () => {
    await page.getByLabel('Reporting year', { exact: true }).selectOption('2023'); await value('6,241,569');
    const k = await get('/api/dashboard/kpis?year=2023'); assert.equal(k.derivedCrimeRate, null); assert.equal(k.totalWomenCrime, 448211);
  });
  await check('latest selection clears stale historical results', async () => { await page.getByLabel('Reporting year', { exact: true }).selectOption('latest'); await value('5,885,867'); });
  await check('state selection and state PDF', async () => { await regions().first().selectOption('delhi'); await value('297,666'); await value('13,396'); await download('delhi', page.getByRole('button', { name: 'Export Briefing', exact: true })); });
  await check('ordered state comparison, qualified history and PDF', async () => {
    await goto('state-comparison'); await regions().nth(0).selectOption('delhi'); await regions().nth(1).selectOption('bihar'); await value('297,666');
    assert.deepEqual((await get('/compare/delhi/bihar?year=2024')).map(r => r.name), ['delhi', 'bihar']);
    await download('comparison', page.getByRole('button', { name: 'Export Historical Comparison' }));
    await page.screenshot({ path: path.join(output, 'comparison.png'), fullPage: true });
  });
  await check('map geometry and State/UT identity', async () => { await goto('india-map'); const delhi = page.getByRole('button', { name: 'Select delhi', exact: true }); await delhi.waitFor(); await delhi.press('Enter'); await value('297,666'); });
  await check('actual persisted graph, provenance edges and year filter', async () => {
    await goto('knowledge-graph'); await regions().first().selectOption('delhi'); await page.getByRole('status').filter({ hasText: /persisted statistical/ }).waitFor();
    const g = await get('/api/graph/delhi?year=2024'); assert.ok(g.nodes.length <= 80 && g.links.length < 200 && g.links.length > 0);
    assert.ok(g.links.some(e => e.type === 'DERIVED_FROM')); assert.ok(g.links.some(e => e.type === 'BELONGS_TO_RELEASE'));
    assert.ok(g.nodes.filter(n => n.group === 'CrimeObservation').every(n => n.referenceYear === 2024));
    await page.screenshot({ path: path.join(output, 'graph.png'), fullPage: true });
  });
  await check('graph category filter uses stored classification identities', async () => {
    const cid = 'ci:category:official-cyber-ipc-bns-2024'; await page.getByLabel('Graph crime category').selectOption(cid);
    const g = await get('/api/graph/delhi?year=2024&category=' + encodeURIComponent(cid));
    assert.ok(g.nodes.filter(n => n.group === 'CrimeObservation').every(n => n.categoryId === cid));
  });
  await check('lineage exposes verified URL, checksum and PDF locator', async () => {
    const state = await get('/api/state/delhi?year=2024'); const lineage = await get('/api/temporal/lineage/' + state.sourceObservationId);
    assert.ok(lineage.sourceUrls.some(u => u.includes('ncrb.mha.gov.in'))); assert.equal(lineage.publicationDate, null);
    assert.equal(JSON.parse(lineage.observation.sourceLocator).pdfPage, 1); assert.ok(lineage.sources.every(s => s.contentSha256.length === 64));
  });
  await check('source/freshness panel and transition disclosure', async () => { await page.getByText('Sources, freshness and comparison limits', { exact: true }).click(); await page.getByText(/2024 contains both IPC and BNS/).first().waitFor(); await page.getByText('Sources, freshness and comparison limits', { exact: true }).click(); });
  await check('unsupported years and newer-year model inputs rejected', async () => { assert.equal((await context.request.get('http://127.0.0.1:5001/api/state/delhi?year=2025')).status(), 404); assert.equal((await context.request.get('http://127.0.0.1:5001/api/predict/delhi?year=2024')).status(), 400); assert.equal((await get('/api/predict/delhi?year=2022')).status, 'experimental'); });
  await check('protected unauthenticated request and UI sign-in enforcement', async () => {
    assert.equal((await context.request.post('http://127.0.0.1:5001/api/officer', { data: { message: 'latest crimes', conversationId: crypto.randomUUID() } })).status(), 401);
    await goto('cio'); const input = page.getByPlaceholder('Query the intelligence network...'); await input.fill('Latest crime totals'); await input.press('Enter'); await page.waitForURL('**/login');
  });
  const env = fs.readFileSync(path.join(ROOT, 'crime-intelligence-ui/.env'), 'utf8');
  const url = env.match(/^VITE_SUPABASE_URL\s*=\s*["']?([^\r\n"']+)/m)?.[1]; if (!url) throw Error('Public frontend auth URL required for isolated auth fixture');
  const storageKey = `sb-${new URL(url).hostname.split('.')[0]}-auth-token`;
  const session = JSON.parse(fs.readFileSync(path.join(output, 'session.local.json'), 'utf8'));
  await context.addInitScript(({ storageKey, session }) => localStorage.setItem(storageKey, JSON.stringify(session)), { storageKey, session });
  await check('authorized test CIO retrieves latest accepted annual evidence', async () => { await goto('cio'); const input = page.getByPlaceholder('Query the intelligence network...'); await input.fill('Latest crime statistics'); await input.press('Enter'); await page.getByText(/India: 5,885,867/).waitFor(); });
  await check('CIO explicit historical year and unavailable current news', async () => { const input = page.getByPlaceholder('Query the intelligence network...'); await input.fill('Delhi crime in 2023'); await input.press('Enter'); await page.getByText(/Delhi: 344,263/).waitFor(); await input.fill('Live Delhi crime news today'); await input.press('Enter'); await page.getByText(/Current events and requested newer periods are unavailable/).waitFor(); });
  await check('mobile latest-year dashboard renders', async () => { await page.setViewportSize({ width: 390, height: 844 }); await goto('dashboard'); await value('5,885,867'); await page.screenshot({ path: path.join(output, 'mobile.png'), fullPage: true }); await page.setViewportSize({ width: 1440, height: 1000 }); });
  await check('loading, API failure, export disabling and retry recovery', async () => {
    let release; const gate = new Promise(resolve => release = resolve);
    await page.route('**/map-data', async route => { await gate; await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: { code: 'DATABASE_UNAVAILABLE', message: 'Database unavailable.' } }) }); });
    await goto('dashboard'); await page.getByText(/Compiling Database Vectors/i).waitFor(); release();
    await page.getByText(/Failed to load dashboard metrics/).waitFor(); assert.equal(await page.getByRole('button', { name: 'Export Briefing', exact: true }).isDisabled(), true);
    await page.unroute('**/map-data'); await page.reload(); await value('5,885,867');
  });
  await check('missing category metric renders unavailable without zero', async () => {
    let done; const completed = new Promise(resolve => done = resolve);
    await page.route('**/api/report?*', async route => { const response = await route.fetch(); const packet = await response.json(); packet.metrics.totalWomenCrime = null; await route.fulfill({ response, json: packet }); done(); });
    await goto('dashboard'); await regions().first().selectOption('delhi'); await completed;
    await page.locator('[title="Crimes Against Women: Data unavailable"]').getByText('Data unavailable', { exact: true }).waitFor(); await page.unroute('**/api/report?*');
  });
  assert.deepEqual(errors, []); results.push({ name: 'no browser runtime errors', passed: true });
  fs.writeFileSync(path.join(ROOT, 'phase5/evidence/browser-tests.json'), JSON.stringify({ results, runtimeErrors: errors, externalRequestsBlocked: true, authentication: 'test signing transport only; no live OAuth claim' }, null, 2) + '\n');
  await browser.close(); console.log(results.length + ' browser checks passed');
}
main().catch(error => { fs.writeFileSync(path.join(ROOT, 'phase5/evidence/browser-failure.json'), JSON.stringify({ results, error: String(error), runtimeErrors: errors }, null, 2)); console.error(error); process.exit(1); });
