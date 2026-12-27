import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import worker from '../.release/production-worker.mjs';
const base='https://suncoast-business-primary-20261227.iammoeskicova0808.workers.dev';
const manifest=JSON.parse(await readFile('.release/manifest.json','utf8'));
const env={ASSETS:{fetch:async(req)=>{const p=new URL(req.url).pathname;if(!manifest[p])return new Response(null,{status:404});return new Response(req.method==='HEAD'?null:await readFile('.release/public'+p),{headers:{'Content-Type':'text/html'}})}}};
const req=(p,method='GET')=>worker.fetch(new Request(base+p,{method}),env);
for(const path of Object.keys(manifest).filter(p=>p!=='/robots.txt'&&p!=='/sitemap.xml')){
 test('exact bytes '+path, async()=>{const res=await req(path);assert.equal(res.status,200);assert.equal(res.headers.get('x-robots-tag'),'noindex, nofollow, noarchive');assert.equal(res.headers.get('cache-control'),'no-store');assert.deepEqual(Buffer.from(await res.arrayBuffer()),await readFile('.release/public'+path));});
}
for(const path of Object.keys(manifest).filter(p=>p.endsWith('/index.html'))){
 test('directory path '+path,async()=>{const r=await req(path.slice(0,-10));assert.equal(r.status,200);assert.deepEqual(Buffer.from(await r.arrayBuffer()),await readFile('.release/public'+path));});
}
for(const [from,to] of [['/it-services','/services/'],['/cybersecurity','/business-security.html'],['/compliance','/wisp-compliance/'],['/contact','/#contact'],['/services','/services/']]){
 test('alias '+from,async()=>{const r=await req(from+'?utm_source=test&gclid=qa');assert.equal(r.status,302);const target=new URL(to,base);target.search='?utm_source=test&gclid=qa';assert.equal(r.headers.get('location'),target.href);});
}
for(const path of ['/api/email-reveal','/security/email-reveal/worker.mjs','/tests/business-pricing.test.js','/CNAME','/not-a-page','/sitemap.xml']){
 test('reject '+path,async()=>assert.equal((await req(path)).status,404));
}
test('POST blocked',async()=>assert.equal((await req('/','POST')).status,405));
test('unknown host blocked',async()=>assert.equal((await worker.fetch(new Request('https://unknown.example/'),env)).status,404));
test('preview disables indexing and form submission',async()=>{const r=await req('/');assert.match(r.headers.get('content-security-policy'),/form-action 'none'/);assert.match(r.headers.get('content-security-policy'),/connect-src 'self'/);assert.match(await (await req('/robots.txt')).text(),/Disallow: \//);});

const prod='https://suncoasttechsupport.com';
const pReq=(p,method='GET')=>worker.fetch(new Request(prod+p,{method}),env);
for(const path of Object.keys(manifest)){
 test('production exact bytes '+path,async()=>{const r=await pReq(path);assert.equal(r.status,200);assert.equal(r.headers.get('x-robots-tag'),null);assert.equal(r.headers.get('content-security-policy'),null);assert.deepEqual(Buffer.from(await r.arrayBuffer()),await readFile('.release/public'+path));});
}
for(const [from,to] of [['/it-services','/services/'],['/cybersecurity','/business-security.html'],['/compliance','/wisp-compliance/'],['/contact','/#contact']]){
 test('production alias '+from,async()=>{const r=await pReq(from+'?utm_source=test&gclid=qa');const expected=new URL(to,prod);expected.search='?utm_source=test&gclid=qa';assert.equal(r.headers.get('location'),expected.href);assert.equal(r.status,302);});
}
test('HTTPS redirect preserves query',async()=>{const r=await worker.fetch(new Request('http://suncoasttechsupport.com/it-services?gclid=qa'),env);assert.equal(r.status,308);assert.equal(r.headers.get('location'),prod+'/it-services?gclid=qa');});
test('production POST denied on static site',async()=>assert.equal((await pReq('/','POST')).status,405));
test('production internal files not served',async()=>assert.equal((await pReq('/tests/business-pricing.test.js')).status,404));
test('Pages CNAME metadata is not served in production',async()=>assert.equal((await pReq('/CNAME')).status,404));
test('production HEAD no body',async()=>{const r=await pReq('/','HEAD');assert.equal(r.status,200);assert.equal(await r.text(),'');});
