import publicFiles from './public-files.json' with {type:'json'};
const ALLOW=new Set(publicFiles);

function headers(env, type='text/plain; charset=utf-8') {
  return new Headers({
    'Content-Type':type,
    'Cache-Control':'no-store',
    'X-Robots-Tag':'noindex, nofollow, noarchive',
    'X-Content-Type-Options':'nosniff',
    'Referrer-Policy':'no-referrer',
    'X-Frame-Options':'DENY',
    'Content-Security-Policy':"connect-src 'self'; form-action 'self'; frame-ancestors 'none'",
    'X-Preview-Source':env.PREVIEW_SOURCE_SHA,
  });
}
export default {
  async fetch(request, env) {
    const url=new URL(request.url);
    if(request.method==='POST' && url.pathname==='/__preview_rsvp' && !url.search) {
      // Body deliberately unread: no storage, logging, email or outgoing fetch.
      const json=(request.headers.get('Accept')||'').includes('application/json');
      return new Response(json ? JSON.stringify({ok:true,preview:true,real_submission:false}) :
        '<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Preview only</title><h1>SIMULATED RSVP</h1><p>No guest record or email was sent.</p><a href="/pages/rsvp.html">Back</a>',
        {status:200,headers:headers(env,json?'application/json':'text/html; charset=utf-8')});
    }
    if(!['GET','HEAD'].includes(request.method))return new Response('Preview blocks writes',{status:405,headers:headers(env)});
    const name=url.pathname==='/' ? 'index.html' : url.pathname==='/private/' ? 'private/index.html' : url.pathname.slice(1);
    if(!ALLOW.has(name))return new Response('Not a preview file',{status:404,headers:headers(env)});
    url.pathname='/'+name;
    const asset=await env.ASSETS.fetch(new Request(url,request));
    const outputHeaders=new Headers(asset.headers);
    for(const [key,value] of headers(env,asset.headers.get('Content-Type')||'application/octet-stream'))outputHeaders.set(key,value);
    return new Response(request.method==='HEAD'?null:asset.body,{status:asset.status,headers:outputHeaders});
  }
};
