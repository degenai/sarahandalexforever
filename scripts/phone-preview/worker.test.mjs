import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.mjs';

test('preview RSVP returns a simulation without forwarding or retaining fields', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = () => { throw new Error('Outbound network is forbidden'); };
  try {
    const response = await worker.fetch(new Request('https://preview.example/__preview_rsvp', {
      method:'POST', body:'name=DISCARD_THIS_TEST_VALUE', headers:{Accept:'application/json'}
    }), {ASSETS:{fetch(){throw new Error('POST must never reach assets');}}, PREVIEW_SOURCE_SHA:'0542b01d8f0871d127597b19898fe1ad1c3aa15c'});
    assert.equal(response.status,200);
    assert.deepEqual(await response.json(),{ok:true,preview:true,real_submission:false});
    assert.equal(response.headers.get('X-Robots-Tag'),'noindex, nofollow, noarchive');
    assert.equal(response.headers.get('Content-Security-Policy'),"connect-src 'self'; form-action 'self'; frame-ancestors 'none'");
  } finally {globalThis.fetch=original;}
});

test('only public paths reach ASSETS, with no redirects and enforced safety headers', async () => {
  const calls=[];
  const env={PREVIEW_SOURCE_SHA:'0542b01d8f0871d127597b19898fe1ad1c3aa15c',ASSETS:{async fetch(r){calls.push(r);return new Response('asset bytes',{headers:{'Content-Type':'text/html','Cache-Control':'public, max-age=3600'}});}}};
  for(const path of ['/pages/rsvp.html?guest=preview','/','/private/']) {
    const response=await worker.fetch(new Request('https://preview.example'+path),env);
    assert.equal(response.status,200,path);
    assert.equal(await response.text(),'asset bytes');
    assert.equal(response.headers.get('Cache-Control'),'no-store');
    assert.equal(response.headers.get('X-Preview-Source'),env.PREVIEW_SOURCE_SHA);
    assert.equal(response.headers.get('X-Robots-Tag'),'noindex, nofollow, noarchive');
    assert.match(response.headers.get('Content-Security-Policy'),/connect-src 'self'; form-action 'self'/);
  }
  assert.deepEqual(calls.map(r=>new URL(r.url).pathname),['/pages/rsvp.html','/index.html','/private/index.html']);
  assert.equal(new URL(calls[0].url).search,'?guest=preview');
});

test('every manifest asset is accessible and HEAD is bodyless', async () => {
  const {readFileSync}=await import('node:fs');
  const allow=JSON.parse(readFileSync(new URL('./public-files.json',import.meta.url)));
  for(const path of allow) {
    for(const method of ['GET','HEAD']) {
      const res=await worker.fetch(new Request('https://preview.example/'+path,{method}),{PREVIEW_SOURCE_SHA:'test',ASSETS:{fetch:async()=>new Response('fixture')}});
      assert.equal(res.status,200,path);
      assert.equal(await res.text(),method==='HEAD'?'':'fixture',path);
    }
  }
});

test('private, tooling and traversal variants never reach ASSETS',async()=>{
  const env={PREVIEW_SOURCE_SHA:'test',ASSETS:{fetch(){throw new Error('Forbidden path forwarded');}}};
  for(const path of ['/.git/config','/.claude/settings.local.json','/CLAUDE.md','/README.md','/worker.mjs','/wrangler.json','/STAGING-MANIFEST.json','/scripts/preview-regressions.py','/%2F.git%2Fconfig','/assets/../.claude/settings.local.json','/assets/%2e%2e/%2e%2e/worker.mjs','/public-files.json','/no-such-page']) {
    const res=await worker.fetch(new Request('https://preview.example'+path),env);
    assert.equal(res.status,404,path);assert.equal(res.headers.get('X-Robots-Tag'),'noindex, nofollow, noarchive');
  }
});

test('all other write methods and endpoints are rejected',async()=>{
  const env={PREVIEW_SOURCE_SHA:'test',ASSETS:{fetch(){throw new Error('Write forwarded');}}};
  for(const method of ['POST','PUT','PATCH','DELETE','OPTIONS']) {
    const res=await worker.fetch(new Request('https://preview.example/pages/rsvp.html',{method}),env);
    assert.equal(res.status,405,method);
  }
  const res=await worker.fetch(new Request('https://preview.example/__preview_rsvp?query=unexpected',{method:'POST'}),env);
  assert.equal(res.status,405);
});

test('native no-JS form response clearly labels the simulation',async()=>{
  const res=await worker.fetch(new Request('https://preview.example/__preview_rsvp',{method:'POST',body:'private-value-not-saved'}),{PREVIEW_SOURCE_SHA:'test'});
  const text=await res.text();assert.equal(res.status,200);assert.match(text,/SIMULATED RSVP/);assert.ok(!text.includes('private-value-not-saved'));
});
