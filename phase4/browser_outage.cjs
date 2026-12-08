const {execFileSync}=require('node:child_process');
const fs=require('node:fs');const path=require('node:path');const assert=require('node:assert/strict');
const ROOT=path.resolve(__dirname,'..');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'C:/Users/aayus/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const lifecycle=action=>execFileSync(path.join(ROOT,'.recovery-local/env/Scripts/python.exe'),['-B','-m','phase4',action,'--role','temporal-test'],{cwd:ROOT,timeout:60000,stdio:'pipe'});
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',route=>route.request().url().startsWith('http://127.0.0.1:')?route.continue():route.abort());
 await page.addInitScript(()=>sessionStorage.setItem('loginPromptDismissed','true'));
 await page.goto('http://127.0.0.1:5173/dashboard');await page.getByText('5,824,946',{exact:true}).first().waitFor();
 lifecycle('stop');
 try{
  assert.equal((await page.request.get('http://127.0.0.1:5001/health/live')).status(),200);
  assert.equal((await page.request.get('http://127.0.0.1:5001/health/ready')).status(),503);
  await page.reload();await page.getByText(/Failed to load dashboard metrics/).waitFor({timeout:30000});
  assert.equal(await page.getByRole('button',{name:'Export Briefing',exact:true}).isDisabled(),true);
  await page.screenshot({path:path.join(ROOT,'.recovery-local/phase4-evidence/real-database-outage.png')});
 }finally{lifecycle('start');}
 assert.equal((await page.request.get('http://127.0.0.1:5001/health/ready')).status(),200);
 await page.reload();await page.getByText('5,824,946',{exact:true}).first().waitFor();assert.deepEqual(errors,[]);
 fs.writeFileSync(path.join(ROOT,'phase4/evidence/browser-database-outage.json'),JSON.stringify({role:'temporal-test',realDatabaseStoppedAndRestarted:true,livenessDuringOutage:200,readinessDuringOutage:503,pdfDisabled:true,browserMetricsRecovered:5824946,runtimeErrors:errors},null,2)+'\n');
 await browser.close();console.log('Real browser/database outage and recovery passed');
})().catch(e=>{console.error(e);process.exit(1)});
