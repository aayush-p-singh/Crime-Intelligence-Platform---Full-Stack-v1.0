/* Browser regression uses an explicitly isolated test server and test signing boundary. */
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const ROOT = path.resolve(__dirname, '..');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'C:/Users/aayus/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const evidence = path.join(ROOT,'.recovery-local/phase4-evidence');
const results=[], errors=[];
async function main(){
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 const context=await browser.newContext({viewport:{width:1440,height:1000},acceptDownloads:true});
 await context.route('**/*',route=> /^(http:\/\/(127\.0\.0\.1|localhost):|data:|blob:)/.test(route.request().url()) ? route.continue() : route.abort());
 await context.addInitScript(()=>sessionStorage.setItem('loginPromptDismissed','true'));
 const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
 const goto=async route=>{await page.goto(`http://127.0.0.1:5173/${route}`);await page.waitForTimeout(1600);};
 const check=async(name,fn)=>{await fn();results.push({name,passed:true});};
 const text=async()=>page.locator('body').innerText();
 const shot=async name=>page.screenshot({path:path.join(evidence,`after-${name}.png`),fullPage:true});
 await check('public home and readiness',async()=>{await goto('home');await page.getByText('1,85,22,541',{exact:true}).waitFor();assert.equal((await context.request.get('http://127.0.0.1:5001/health/ready')).status(),200);await shot('home');});
 await check('national dashboard and historical chart',async()=>{await goto('dashboard');await page.getByText('5,824,946',{exact:true}).first().waitFor();assert.match(await text(),/445,256/);assert.match(await text(),/2020-2022/);await shot('dashboard');});
 const download=async(name,button)=>{const promise=page.waitForEvent('download');await button.click();const d=await promise;await d.saveAs(path.join(evidence,`${name}.pdf`));};
 await check('national PDF export',()=>download('national',page.getByRole('button',{name:'Export Briefing',exact:true})));
 await check('state selection and state PDF',async()=>{await page.locator('select').first().selectOption('delhi');await page.getByText('320,274',{exact:true}).first().waitFor();assert.match(await text(),/14,247/);await download('delhi',page.getByRole('button',{name:'Export Briefing',exact:true}));});
 await check('ordered state comparison and PDF',async()=>{await goto('state-comparison');await page.locator('select').nth(0).selectOption('delhi');await page.locator('select').nth(1).selectOption('bihar');await page.getByText('320,274',{exact:true}).first().waitFor();const response=await context.request.get('http://127.0.0.1:5001/compare/delhi/bihar');assert.deepEqual((await response.json()).map(x=>x.name),['delhi','bihar']);await shot('state-comparison');await download('comparison',page.getByRole('button',{name:'Export Historical Comparison'}));});
 await check('map geometry selection and unavailable current metric',async()=>{await goto('india-map');await page.getByRole('button',{name:'Select delhi',exact:true}).waitFor();assert.equal(await page.getByRole('button',{name:'Select unavailable jurisdiction',exact:true}).count(),0);await page.getByRole('button',{name:'Select delhi',exact:true}).press('Enter');await page.waitForTimeout(800);assert.match(await text(),/320,274/);assert.match(await text(),/unavailable/i);await shot('india-map');});
 await check('genuine persisted graph and source/category inspection',async()=>{
   await goto('knowledge-graph');await page.locator('select').first().selectOption('delhi');await page.getByRole('status').filter({hasText:/persisted statistical/}).waitFor();
   const response=await context.request.get('http://127.0.0.1:5001/api/graph/delhi');assert.equal(response.headers()['x-crime-intel-reader'],'temporal');
   const g=await response.json();assert.equal(g.nodes.length,19);assert.ok(g.links.length>0);assert.equal(g.readerMode,'temporal');
   assert.ok(g.links.some(r=>r.type==='DERIVED_FROM'));assert.ok(g.links.some(r=>r.type==='BELONGS_TO_RELEASE'));
   const search=page.getByPlaceholder('Search entities or metrics...');await search.fill('ipc_sll');await page.getByRole('option',{name:'ipc_sll_statewise.csv',exact:true}).click();
   const source=g.nodes.find(n=>n.artifact==='data/ipc_sll_statewise.csv');await page.getByText(source.contentSha256,{exact:true}).waitFor();
   await shot('graph-source-inspection');await search.fill('Aggregate IPC');await page.getByRole('option',{name:'Aggregate IPC and SLL registered crimes',exact:true}).click();
   await page.getByText(/Mutually exclusive jurisdictions may be summed/).waitFor();await shot('knowledge-graph');
 });
 await check('year-aware queries, source lineage and missing population',async()=>{
   const observations=await(await context.request.get('http://127.0.0.1:5001/api/temporal/observations/delhi?year=2021&metric=registered_cases')).json();assert.equal(observations.observations[0].value,306389);
   const lineage=await(await context.request.get('http://127.0.0.1:5001/api/temporal/lineage/'+observations.observations[0].id)).json();assert.equal(lineage.publicationDate,null);assert.deepEqual(lineage.sourceUrls,[]);assert.ok(lineage.sources.every(s=>s.contentSha256.length===64));
   const population=await(await context.request.get('http://127.0.0.1:5001/api/temporal/population/telangana?year=2011')).json();assert.equal(population.observations[0].availability,'unavailable');assert.equal('value' in population.observations[0],false);
 });
 await check('protected request without token rejected',async()=>{const r=await context.request.post('http://127.0.0.1:5001/api/officer',{data:{message:'Delhi',conversationId:crypto.randomUUID()}});assert.equal(r.status(),401);await goto('cio');await shot('cio');await page.getByPlaceholder('Query the intelligence network...').fill('Delhi crimes in 2022');await page.getByPlaceholder('Query the intelligence network...').press('Enter');await page.waitForURL('**/login');await shot('login');});
 const env=fs.readFileSync(path.join(ROOT,'crime-intelligence-ui/.env'),'utf8');
 const url=env.match(/^VITE_SUPABASE_URL\s*=\s*["']?([^\r\n"']+)/m)?.[1];
 if(!url)throw Error('Public frontend Supabase URL needed for isolated session fixture');
 const storageKey=`sb-${new URL(url).hostname.split('.')[0]}-auth-token`;
 const session=JSON.parse(fs.readFileSync(path.join(evidence,'session.local.json'),'utf8'));
 await context.addInitScript(({storageKey,session})=>localStorage.setItem(storageKey,JSON.stringify(session)),{storageKey,session});
 await check('authorized test CIO historical retrieval and followup',async()=>{await goto('cio');const input=page.getByPlaceholder('Query the intelligence network...');await input.fill('Delhi registered crimes in 2022');await input.press('Enter');await page.getByText(/Delhi, 2022: 320,274/).waitFor();await input.fill('And crimes against women?');await input.press('Enter');await page.getByText(/Delhi: 14,247/).waitFor();await shot('cio-authorized');});
 await check('unsupported current-data request discloses limitation',async()=>{const input=page.getByPlaceholder('Query the intelligence network...');await input.fill('Latest Delhi crime news today');await input.press('Enter');await page.getByText(/Current information is unavailable here/).waitFor();});
 await check('mobile dashboard renders',async()=>{await page.setViewportSize({width:390,height:844});await goto('dashboard');await page.getByText('5,824,946',{exact:true}).first().waitFor();await shot('dashboard-mobile');await page.setViewportSize({width:1440,height:1000});});
 await check('loading state and API outage fail gracefully; retry restores metrics',async()=>{
   let release;const gate=new Promise(resolve=>release=resolve);
   await page.route('**/map-data',async route=>{await gate;await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({error:{code:'DATABASE_UNAVAILABLE',message:'Historical database unavailable.'}})});});
   await goto('dashboard');assert.match(await text(),/Compiling Database Vectors/i);release();
   await page.getByText(/Failed to load dashboard metrics/).waitFor({timeout:20000});assert.equal(await page.getByRole('button',{name:'Export Briefing',exact:true}).isDisabled(),true);await shot('dashboard-outage');
   await page.unroute('**/map-data');await page.reload();await page.getByText('5,824,946',{exact:true}).first().waitFor();
 });
 await check('missing metric renders unavailable without zero',async()=>{
   let fulfilled;const completed=new Promise(resolve=>fulfilled=resolve);
   await page.route('**/api/report?*',async route=>{const response=await route.fetch();const packet=await response.json();packet.metrics.totalWomenCrime=null;await route.fulfill({response,json:packet});fulfilled();});
   await goto('dashboard');await page.locator('select').first().selectOption('delhi');await completed;
   const card=page.locator('[title="Crimes Against Women: Data unavailable"]');
   await card.getByText('Data unavailable',{exact:true}).waitFor();
   await card.scrollIntoViewIfNeeded();await shot('missing-women-count');
   await page.unroute('**/api/report?*');
 });
 assert.deepEqual(errors,[]);results.push({name:'no browser runtime errors',passed:true});
 fs.writeFileSync(path.join(ROOT,'phase4/evidence/browser-tests.json'),JSON.stringify({testServer:'isolated test database; test-only signed authentication',externalRequestsBlocked:true,results,runtimeErrors:errors},null,2)+'\n');
 await browser.close();console.log(`${results.length} browser checks passed; ${errors.length} runtime errors`);
}
main().catch(error=>{fs.writeFileSync(path.join(ROOT,'phase4/evidence/browser-failure.json'),JSON.stringify({results,error:String(error),runtimeErrors:errors},null,2));console.error(error);process.exit(1);});
