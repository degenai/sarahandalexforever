"""Isolated Chromium regression fixtures. No live browser network is permitted.
Run: python scripts/preview-regressions.py --output <outside-site.json>
Requires playwright and installed Chrome; no browser download/server needed.
"""
import argparse
import base64
import hashlib
import json
import mimetypes
import re
import time
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://sarahandalexforever.com'
CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe'
FORM = 'https://formspree.io/f/mqejyqrv'
BEACON = 'https://static.cloudflareinsights.com/beacon.min.js'
ANIME = 'https://cdn.jsdelivr.net/npm/animejs@4.5.0/+esm'
GSAP = 'https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js'
GSAP_BYTES = None
PUBLIC_HTML = ['index.html', 'desktop.html', 'mobile.html', '404.html', 'private/index.html'] + sorted(str(p.relative_to(ROOT)).replace('\\','/') for p in (ROOT/'pages').glob('*.html'))
TIMER = "const st=window.setTimeout.bind(window);window.setTimeout=(fn,ms,...a)=>st(fn,ms===30000?120:ms,...a);"
STALLED = "window.fetch=(u,o)=>Promise.resolve(new Response(new ReadableStream({start(c){o.signal.addEventListener('abort',()=>c.error(new DOMException('fixture abort','AbortError')));}}),{status:422}));"
CANARY = 'window.moduleCanary=true;export const animate=()=>{};export const stagger=()=>0;export const createSpring=()=>{};'

class Harness:
    def __init__(self, browser, *, mode='ok', init='', motion='reduce', slow=False, gsap=False, canary=False, no_integrity=False, csp_page=None, early_clear=False):
        self.ctx = browser.new_context(viewport={'width':390,'height':844}, reduced_motion=motion, service_workers='block')
        self.posts=[]; self.blocked=[]; self.errors=[]; self.held=[]; self.beacons=[]
        if init: self.ctx.add_init_script(init)
        def route(r):
            req=r.request; u=urlparse(req.url)
            # Explicit fixtures are the ONLY permitted writes, always fulfilled here.
            if req.method not in ('GET','HEAD','OPTIONS'):
                if req.url==FORM and req.method=='POST':
                    self.posts.append({'type':req.resource_type,'body':req.post_data})
                    if mode=='network': r.abort(); return
                    if req.resource_type=='document':
                        r.fulfill(content_type='text/html',body='<h1>CAPTCHA FIXTURE ONLY</h1>'); return
                    if mode=='422' or (mode in ('captcha','retry') and len(self.posts)==1):
                        r.fulfill(status=422,content_type='application/json',body=json.dumps({'errors':[{'message':'reCAPTCHA required' if mode=='captcha' else 'Fixture validation error'}]})); return
                    r.fulfill(content_type='application/json',body='{"ok":true}'); return
                if csp_page and req.url==BASE+'/cdn-cgi/rum' and req.method=='POST':
                    self.beacons.append(req.url); r.fulfill(status=204,body=''); return
                self.blocked.append(req.url); r.abort(); return
            if csp_page and req.url==BEACON:
                r.fulfill(content_type='application/javascript',body="window.beaconRan=true;navigator.sendBeacon('/cdn-cgi/rum','fixture');"); return
            if req.url==GSAP and slow:
                self.held.append(r); return
            if req.url==GSAP and gsap:
                r.fulfill(content_type='application/javascript',headers={'Access-Control-Allow-Origin':'*'},body=GSAP_BYTES); return
            if req.url==ANIME and canary:
                r.fulfill(content_type='application/javascript',headers={'Access-Control-Allow-Origin':'*'},body=CANARY); return
            if u.netloc!='sarahandalexforever.com':
                self.blocked.append(req.url); r.abort(); return
            name=u.path.lstrip('/') or 'index.html'
            if name=='private/': name='private/index.html'
            if csp_page and name=='csp-fixture.html': name=csp_page
            # Static public allowlist, never serve repo/config/source tools.
            f=ROOT/name
            if name not in PUBLIC_HTML and not (name.startswith('assets/') and f.suffix in ('.js','.css','.webp','.png','.jpg','.svg','.ics')) and name not in ('favicon.svg','favicon-32.png','apple-touch-icon.png'):
                r.fulfill(status=404,body='not public'); return
            if not f.is_file(): r.fulfill(status=404,body='missing'); return
            body=f.read_bytes()
            if name=='assets/js/rsvp.js' and early_clear:
                # Mutation control: reproduce the original defect in memory.
                body=body.replace(b'\r\n',b'\n')
                needle=b'}).then(function (res) {'
                assert body.count(needle)==1, 'early-clear mutation needle changed'
                mutated=body.replace(needle,needle+b'\n    clearTimeout(timeoutId);')
                assert mutated!=body, 'mutation must never silently become a no-op'
                body=mutated
            if name=='pages/rsvp.html' and no_integrity:
                body=re.sub(rb' integrity="sha384-[^"]+"', b'', body)
            if csp_page and name==csp_page:
                # Isolate each actual policy, removing router/animation scripts only in memory.
                text=re.sub(r'<script\b[^>]*>.*?</script>', '', body.decode(), flags=re.S)
                probe='<script src="'+BEACON+'"></script><script src="https://unrelated.invalid/probe.js"></script><script>fetch("https://unrelated.invalid/collect").catch(()=>{});</script>'
                body=text.replace('</body>',probe+'</body>').encode()
            r.fulfill(content_type=mimetypes.guess_type(f.name)[0] or 'application/octet-stream',body=body)
        self.ctx.route('**/*',route)
        self.page=self.ctx.new_page()
        self.page.on('pageerror',lambda e:self.errors.append(str(e)))
    def open(self,path='pages/rsvp.html'):
        self.page.goto(BASE+'/'+path,wait_until='commit' if self.held else 'domcontentloaded')
        self.page.wait_for_timeout(100)
        return self.page
    def close(self):
        for r in self.held:
            try: r.abort()
            except Exception: pass
        self.held.clear()
        self.ctx.close()

def fill(page,attend='yes'):
    page.locator('#rsvp-name').fill('PREVIEW FIXTURE NOT SENT')
    page.locator('#rsvp-email').fill('fixture@example.invalid')
    if attend: page.locator('.yn-btn.'+('yes' if attend=='yes' else 'no')).click()
    if attend=='yes':
        page.locator('#rsvp-party').select_option('2'); page.locator('#rsvp-guests').fill('Fixture One and Two')

def state(p):
    return p.evaluate("""() => ({url:location.href,form:!!document.querySelector('#rsvp-form')?.getClientRects().length,success:!!document.querySelector('#rsvp-success')?.getClientRects().length,message:document.querySelector('#rsvp-success-msg')?.innerText,error:document.querySelector('#rsvp-error')?.innerText,errorVisible:!!document.querySelector('#rsvp-error')?.getClientRects().length,disabled:document.querySelector('#rsvp-submit')?.disabled,button:document.querySelector('#rsvp-submit')?.innerText,attending:document.querySelector('#rsvp-attending')?.value,name:document.querySelector('#rsvp-name')?.value,sid:document.querySelector('#rsvp-sid')?.value})""")

def run(browser):
    results=[]
    def case(name,fn,**opts):
        h=Harness(browser,**opts)
        try:
            detail=fn(h)
            assert not h.errors, h.errors
            results.append({'case':name,'pass':True,'detail':detail,'fixture_posts':len(h.posts)})
        except Exception as e:
            results.append({'case':name,'pass':False,'error':str(e),'state':state(h.page) if not h.page.is_closed() else None})
        finally: h.close()
        print(('PASS ' if results[-1]['pass'] else 'FAIL ')+name,flush=True)
    def neutral(h):
        p=h.open('pages/rsvp.html?guest=test&sent=1#reply'); s=state(p)
        assert s['form'] and not s['success'], s
        assert s['errorVisible'] and 'confirm' in s['error'].lower(), s
        assert '?guest=test#reply' in s['url'], s
        assert not s['attending'],s
        assert not h.posts
        stored=p.evaluate("() => {try{return localStorage.getItem('rsvp-sent')}catch(_){return null}}")
        assert stored is None,stored
        pending=p.evaluate("() => {try{return localStorage.getItem('rsvp-pending')}catch(_){return null}}")
        assert pending is None,pending
        return s
    case('F02 unsolicited query is neutral',neutral)
    case('F02 pending attempt is not proof',neutral,init="localStorage.setItem('rsvp-pending','no');")
    case('F05 storage object denied',neutral,init="Object.defineProperty(window,'localStorage',{get(){throw new DOMException('fixture','SecurityError')}});")
    for method in ('getItem','setItem'):
        case('F05 neutral return blocked '+method,neutral,init=f"Storage.prototype.{method}=()=>{{throw new DOMException('fixture','SecurityError')}};")
    def focus(h):
        p=h.open();fill(p,'');p.locator('#rsvp-submit').click()
        assert p.locator('.yn-btn').first.evaluate('(e)=>e===document.activeElement')
        assert not h.posts
        return state(p)
    case('F03 attendance focus',focus)
    def stalled(h):
        p=h.open();fill(p);p.locator('#rsvp-submit').click();p.wait_for_timeout(450);s=state(p)
        assert not s['disabled'] and s['errorVisible'],s
        assert 'too long' in s['error'],s
        return s
    case('F04 stalled native response body',stalled,init=TIMER+STALLED)
    def timeout_mutation(h):
        p=h.open();fill(p);p.locator('#rsvp-submit').click();p.wait_for_timeout(450);s=state(p)
        assert s['disabled'] and not s['errorVisible'],s
        return s
    case('F04 mutation canary detects cleared watchdog',timeout_mutation,init=TIMER+STALLED,early_clear=True)
    def bfcache(h):
        p=h.open();fill(p);before=state(p)
        p.locator('#rsvp-submit').click();p.wait_for_url('https://formspree.io/**');p.go_back(wait_until='commit');p.wait_for_timeout(250)
        s=state(p);shows=p.evaluate('window.shows')
        assert True in shows,shows
        assert not s['disabled'] and s['button']=='SEND RSVP',s
        assert s['name']==before['name'] and s['sid']==before['sid'] and s['attending']=='yes',s
        assert len(h.posts)==2,h.posts
        p.locator('#rsvp-submit').click();p.wait_for_timeout(150)
        assert len(h.posts)==3,h.posts
        assert before['sid'] in h.posts[2]['body'],h.posts[2]
        assert state(p)['success'],state(p)
        return {'restored_state':s,'persisted':shows,'resend_state':state(p),'fixture_posts':len(h.posts)}
    case('F01 actual CAPTCHA BFCache back',bfcache,mode='captcha',init="window.shows=[];addEventListener('pageshow',e=>shows.push(e.persisted));")
    def concurrent(h):
        p=h.open();fill(p)
        p.evaluate("document.querySelector('#rsvp-form').requestSubmit();window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}));document.querySelector('#rsvp-form').requestSubmit();")
        assert p.evaluate('window.fetchCount')==1
        assert state(p)['disabled']
        return state(p)
    case('F01 active AJAX stays locked across pageshow',concurrent,init="window.fetchCount=0;window.fetch=()=>{fetchCount++;return new Promise(()=>{})};")
    def success(h,attend='yes'):
        p=h.open();fill(p,attend);p.locator('#rsvp-submit').click();p.wait_for_timeout(150);s=state(p)
        assert s['success'] and not s['form'],s
        assert s['message']==('THANK YOU' if attend=='no' else 'RSVP SENT'),s
        return s
    case('AJAX attending success',success)
    case('AJAX decline success',lambda h:success(h,'no'))
    def decline_after_answers(h,native=False):
        # A guest fills in the attending answers, then declines: none of those answers may be sent, the keys stay.
        p=h.open();fill(p,'yes');p.locator('#rsvp-diet').fill('Fixture allergy');p.locator('#rsvp-song').fill('Fixture song')
        p.locator('.yn-btn.no').click();p.locator('#rsvp-submit').click();p.wait_for_timeout(250)
        assert len(h.posts)==(2 if native else 1),h.posts
        for post in h.posts:
            body=(post['body'] or '').replace('+',' ')
            for stale in ('Fixture One','Fixture allergy','Fixture song','name="party_size"\r\n\r\n2','party_size=2'):
                assert stale not in body,(stale,post)
            assert 'guest_names' in body and 'party_size' in body,post
        if not native:
            s=state(p); assert s['success'] and s['message']=='THANK YOU',s
        return {'fixture_posts':len(h.posts),'types':[x['type'] for x in h.posts]}
    case('decline sends no stale guest answers',decline_after_answers)
    case('decline sends no stale guest answers through the CAPTCHA fallback',lambda h:decline_after_answers(h,True),mode='captcha')
    for method in ('getItem','setItem'):
        case('F05 verified AJAX blocked '+method,success,init=f"Storage.prototype.{method}=()=>{{throw new DOMException('fixture','SecurityError')}};")
    def reload_again(h):
        success(h);p=h.page;p.reload();p.wait_for_timeout(100)
        assert state(p)['success'];old=state(p)['sid'];p.locator('#rsvp-again').click();s=state(p)
        assert s['form'] and not s['success'] and not s['attending'] and not s['name'] and s['sid']!=old,s
        assert p.locator('#rsvp-name').evaluate('(e)=>e===document.activeElement')
        return s
    case('saved success reload and send another',reload_again)
    def existing(h):
        p=h.open();s=state(p);assert s['success'] and s['message']=='THANK YOU',s;return s
    case('existing saved decline',existing,init="localStorage.setItem('rsvp-sent','no:12345');")
    def recover(h):
        p=h.open();fill(p);p.locator('#rsvp-submit').click();p.wait_for_timeout(200);s=state(p)
        assert s['form'] and not s['disabled'] and s['errorVisible'] and not s['success'],s
        return s
    case('422 recoverable error',recover,mode='422')
    case('network recoverable error',recover,mode='network')
    def retry(h):
        recover(h);p=h.page;sid=state(p)['sid'];p.locator('#rsvp-submit').click();p.wait_for_timeout(150)
        assert state(p)['success'] and state(p)['sid']==sid,state(p)
        assert len(h.posts)==2,h.posts
        return state(p)
    case('422 retry actually sends and succeeds',retry,mode='retry')
    def timeout_retry(h):
        stalled(h);p=h.page;sid=state(p)['sid'];p.evaluate('window.fetch=window.originalFetch');p.locator('#rsvp-submit').click();p.wait_for_timeout(100)
        assert state(p)['success'] and state(p)['sid']==sid,state(p)
        return state(p)
    case('timeout retry actually sends and succeeds',timeout_retry,init='window.originalFetch=window.fetch;'+TIMER+STALLED)
    def malformed(h):
        p=h.open('pages/rsvp.html?sent=10#reply');s=state(p)
        assert s['form'] and not s['success'] and not s['errorVisible'] and '?sent=10#reply' in s['url'],s
        return s
    case('return flag exact match',malformed)
    for home,other in [('desktop.html','mobile.html'),('mobile.html','desktop.html')]:
        def context(h,home=home,other=other):
            p=h.open(home+'?guest=abc%20def&x=2#reply');href=p.locator('.view-switch').get_attribute('href')
            p.locator('.view-switch').click();assert p.url==BASE+'/'+other+'?guest=abc%20def&x=2#reply',p.url
            return {'href':href,'url':p.url}
        case('N01 context '+home,context)
        def slow(h,home=home):
            p=h.page;p.goto(BASE+'/'+home,wait_until='commit');p.wait_for_timeout(350)
            days=p.locator('#days').inner_text();assert days not in ('---','--',''),days
            assert h.held,'GSAP was not held'
            for r in h.held:r.abort()
            p.wait_for_timeout(100)
            return {'countdown_while_CDN_pending':days}
        case('N02 slow CDN '+home,slow,slow=True)
        def reduced(h,home=home):
            p=h.open(home);assert p.locator('#days').inner_text() not in ('---','--','')
            return {'countdown':p.locator('#days').inner_text(),'motion':'reduce; CDN blocked'}
        case('reduced motion with CDN blocked '+home,reduced)
        if GSAP_BYTES:
            for motion in ('reduce','no-preference'):
                def entrance(h,home=home,motion=motion):
                    p=h.open(home)
                    observed=p.evaluate("({loaded:!!window.gsap,tweens:window.gsap?.globalTimeline.getChildren().length})")
                    assert observed['loaded']
                    assert (observed['tweens']==0) if motion=='reduce' else (observed['tweens']>0),observed
                    p.wait_for_timeout(3100)
                    assert p.locator('.countdown').evaluate('(e)=>Number(getComputedStyle(e).opacity)')==1
                    return observed
                case('real SRI GSAP entrance '+home+' '+motion,entrance,gsap=True,motion=motion)
    for page in PUBLIC_HTML:
        def csp(h,page=page):
            p=h.open('csp-fixture.html');p.wait_for_timeout(100)
            assert p.evaluate('window.beaconRan===true'),'beacon script blocked'
            assert len(h.beacons)==1,h.beacons
            assert not any('unrelated.invalid' in url for url in h.blocked),'unrelated origin reached network routing'
            return {'policy_from':page,'transport':h.beacons}
        case('N03 CSP script/transport/negative '+page,csp,csp_page=page)
    for no_integrity in (False,True):
        def sri(h,no_integrity=no_integrity):
            p=h.open();ran=p.evaluate('window.moduleCanary===true');assert ran==no_integrity,ran
            return {'canary_executed':ran,'integrity_removed_in_memory':no_integrity}
        case('SRI canary '+str(no_integrity),sri,canary=True,no_integrity=no_integrity)
    return results

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);ap.add_argument('--gsap-fixture');args=ap.parse_args()
    if args.gsap_fixture:
        GSAP_BYTES=Path(args.gsap_fixture).read_bytes()
        assert base64.b64encode(hashlib.sha384(GSAP_BYTES).digest()).decode()=='g4NTh/Iv5PPU4xPyhEWqPcwtNXOvdaDI8LLnyYfyNZOjKJeYQyjzQ9X5275eBjpt'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=CHROME,headless=True,ignore_default_args=['--disable-back-forward-cache'])
        try: results=run(browser)
        finally: browser.close()
    receipt={'source':str(ROOT),'cases':len(results),'passed':sum(r['pass'] for r in results),'failed':sum(not r['pass'] for r in results),'real_network_requests':0,'results':results}
    Path(args.output).write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in receipt.items() if k!='results'},indent=2))
    raise SystemExit(bool(receipt['failed']))
