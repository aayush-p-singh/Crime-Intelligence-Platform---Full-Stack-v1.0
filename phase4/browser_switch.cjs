/* Run once in legacy mode, then again after restarting the isolated server in temporal mode. */
const fs=require('node:fs');const path=require('node:path');const assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'C:/Users/aayus/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const expected=process.argv[2];if(!['legacy','temporal'].includes(expected))throw Error('Explicit expected reader mode required');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>r.request().url().startsWith('http://127.0.0.1:')?r.continue():r.abort());
 await page.addInitScript(()=>sessionStorage.setItem('loginPromptDismissed','true'));
 let observed=false;page.on('response',r=>{if(r.url()==='http://127.0.0.1:5001/map-data'&&r.headers()['x-crime-intel-reader']===expected)observed=true});
 await page.goto('http://127.0.0.1:5173/dashboard');await page.getByText('5,824,946',{exact:true}).first().waitFor();assert.ok(observed);
 const ready=await(await page.request.get('http://127.0.0.1:5001/health/ready')).json();assert.equal(ready.readerMode,expected);assert.equal(ready.status,'ready');
 await page.goto('http://127.0.0.1:5173/knowledge-graph');await page.locator('select').first().selectOption('delhi');
 const graph=await(await page.request.get('http://127.0.0.1:5001/api/graph/delhi')).json();assert.equal(graph.readerMode,expected);
 if(expected==='legacy'){assert.equal(graph.links.length,0);await page.getByRole('status').filter({hasText:/Legacy State projection/}).waitFor();}
 else{assert.ok(graph.links.length>0);await page.getByRole('status').filter({hasText:/persisted statistical/}).waitFor();}
 assert.equal((await page.request.post('http://127.0.0.1:5001/api/officer',{data:{message:'Delhi'}})).status(),401);
 assert.equal((await page.request.get('http://127.0.0.1:5001/api/temporal/observations/delhi?year=2020')).status(),expected==='temporal'?200:409);
 assert.deepEqual(errors,[]);
 const file=path.join(__dirname,'evidence/reader-switch-browser.json');const previous=fs.existsSync(file)?JSON.parse(fs.readFileSync(file,'utf8')):[];
 previous.push({readerMode:expected,totalCrime:5824946,graphLinks:graph.links.length,authRequired:true,runtimeErrors:errors});fs.writeFileSync(file,JSON.stringify(previous,null,2)+'\n');
 await browser.close();console.log(`Browser verified explicit ${expected} reader switch`);
})().catch(e=>{console.error(e);process.exit(1)});
