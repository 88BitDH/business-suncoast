const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try {
 for(const width of [375,768,1440]){
 const page=await browser.newPage({viewport:{width,height:900}});
 // No external requests or real lead submission in QA.
 await page.route('**/*',r=>r.request().url().startsWith('http://127.0.0.1:8765/')?r.continue():r.abort());
 for(const path of ['/','/business-security.html','/startups/','/managed-it/','/services/','/microsoft-365/','/it-support/']){
 const res=await page.goto('http://127.0.0.1:8765'+path);
 assert.equal(res.status(),200,path);
 assert.equal(await page.locator('h1').count(),1,path+' heading');
 assert.equal(await page.locator('.sc-nav').getByText('Pricing & Plans',{exact:true}).count(),1,path+' navigation');
 const duplicateIds=await page.evaluate(()=>{const ids=[...document.querySelectorAll('[id]')].map(x=>x.id);return [...new Set(ids.filter((id,i)=>ids.indexOf(id)!==i))]});
 assert.deepEqual(duplicateIds,[],path+' duplicate IDs');
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2);
 assert.equal(overflow,false,path+' horizontal overflow at '+width);
 }
 await page.goto('http://127.0.0.1:8765/managed-it/?email=1&aura=1&privacy=1&management=1#build-your-package');
 await page.locator('#users').fill('5');
 await page.locator('#auraUsers').fill('3');
 await page.locator('#estimate-totals').getByText('Known monthly: $120.00',{exact:false}).waitFor();
 await page.locator('#managementCovered').check();
 assert.match(await page.locator('#estimate-totals').innerText(),/Known monthly: \$45.00/);
 await page.locator('#package-request').click();
 const help=await page.locator('#leadForm textarea[name="help"]').inputValue();
 assert.match(help,/\$180.00\/year/);
 assert.match(help,/\$349.00/);
 assert.match(help,/\$45.00/);
 await page.locator('#msStatus').selectOption('new');
 assert.equal(await page.locator('#package-email-security').isDisabled(),true);
 assert.equal(await page.locator('#package-email-security').isChecked(),false);
 await page.close();
 console.log('PASS browser viewport',width);
 }
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
