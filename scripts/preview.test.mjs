import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import vm from 'node:vm';
const root = fileURLToPath(new URL('../',import.meta.url));
const read = name => readFileSync(join(root,name),'utf8');
const pages = ['index.html','desktop.html','mobile.html','404.html','private/index.html',...readdirSync(join(root,'pages')).filter(n=>n.endsWith('.html')).map(n=>'pages/'+n)];
const expectedPolicy = "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net https://static.cloudflareinsights.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self' https://formspree.io; frame-src https://www.youtube-nocookie.com; object-src 'none'; base-uri 'self'; form-action 'self' https://formspree.io; upgrade-insecure-requests;";
test('all public HTML policies agree; only automatic beacon script origin added',()=>{
  for(const page of pages) {
    const csp = read(page).match(/http-equiv="Content-Security-Policy" content="([^"]+)"/)[1];
    assert.equal(csp,expectedPolicy,page);
  }
});
for(const [home,selectors,delays] of [
  ['desktop.html',['.sign-board','.post-legs','.names','.subtitle','.countdown','.date-stamp','.hearts','.cal-row'],[.2,.7,1,1.25,1.45,1.7,1.9,2.1]],
  ['mobile.html',['.card','.names','.subtitle','.countdown','.date-stamp','.hearts','.cal-row'],[.2,.9,1.1,1.3,1.6,1.8,2]],
]) {
  test(`${home}: countdown precedes optional CDN and entrance follows`,()=>{
    const html=read(home);
    assert.ok(html.indexOf('tick();')<html.indexOf('<script src="https://cdnjs.cloudflare.com'));
    assert.ok(html.indexOf('gsap.from(')>html.indexOf('<script src="https://cdnjs.cloudflare.com'));
  });
  test(`${home}: original entrance sequence, reduced motion and absent library`,()=>{
    const code=[...read(home).matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('gsap.from('));
    for(const reduced of [false,true]) for(const loaded of [false,true]) {
      const calls=[]; const gsap={from:(selector,opts)=>calls.push({selector,delay:opts.delay})};
      vm.runInNewContext(code,{window:{gsap:loaded?gsap:undefined,matchMedia:()=>({matches:reduced})},gsap});
      assert.deepEqual(calls.map(c=>c.selector),loaded&&!reduced?selectors:[]);
      assert.deepEqual(calls.map(c=>c.delay),loaded&&!reduced?delays:[]);
    }
  });
}
test('static no-JS redirect boundary remains explicit and unchanged',()=>{
  assert.ok(read('index.html').includes('<noscript><meta http-equiv="refresh" content="0; url=desktop.html"></noscript>'));
});
