"""Stage only the reviewed public asset allowlist, from immutable Git objects."""
from pathlib import Path
import hashlib,json,re,shutil,subprocess,sys
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
OUT=Path(sys.argv[1]).resolve()
SHA='0542b01d8f0871d127597b19898fe1ad1c3aa15c'
NAME='sarah-alex-review-0542b01'
allow=json.loads((HERE/'public-files.json').read_text(encoding='utf-8'))
assert len(allow)==len(set(allow))==55
public=OUT/'public'
public.mkdir(parents=True,exist_ok=True)
existing={str(p.relative_to(public)).replace('\\','/') for p in public.rglob('*') if p.is_file()}
assert existing<=set(allow), 'Unexpected files already in publish directory'
banner='<aside role="status" style="position:relative;z-index:9999;background:#fff1ba;color:#241900;padding:12px 16px;text-align:center;font:14px/1.45 Arial,sans-serif;overflow-wrap:anywhere">PREVIEW ONLY &middot; RSVP sends are simulated.<br>No guest records or emails.</aside>'
manifest=[]
for name in allow:
    assert not name.startswith(('/', '.')) and '..' not in Path(name).parts
    source=subprocess.check_output(['git','show',SHA+':'+name],cwd=REPO)
    output=source
    if name.endswith('.html'):
        text=source.decode('utf-8')
        text=re.sub(r'<meta\s+name=[\"\']robots[\"\'][^>]*>','',text,flags=re.I)
        text=text.replace('</head>','<meta name="robots" content="noindex, nofollow, noarchive">\n</head>')
        text=text.replace('https://formspree.io/f/mqejyqrv','/__preview_rsvp')
        text=text.replace('https://sarahandalexforever.com/pages/rsvp.html?sent=1','/pages/rsvp.html?sent=1')
        text=text.replace('<body>','<body>'+banner)
        output=text.encode('utf-8')
    dest=public/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(output)
    manifest.append({'path':name,'source_sha256':hashlib.sha256(source).hexdigest(),'preview_sha256':hashlib.sha256(output).hexdigest(),'bytes':len(output)})
for name in ('worker.mjs','public-files.json'):
    shutil.copy2(HERE/name,OUT/name)
config={'name':NAME,'main':'worker.mjs','compatibility_date':'2026-09-21','workers_dev':True,'preview_urls':False,'routes':[],
 'assets':{'directory':'./public','binding':'ASSETS','run_worker_first':True,'html_handling':'none','not_found_handling':'none'},
 'vars':{'PREVIEW_SOURCE_SHA':SHA},'observability':{'enabled':False}}
(OUT/'wrangler.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
receipt={'source_commit':SHA,'worker_name':NAME,'public_files':manifest,'file_count':len(manifest),'authenticated':False,'search_indexing':'noindex, nofollow, noarchive','production_mutation':False}
(OUT/'STAGING-MANIFEST.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
print(json.dumps({'worker':NAME,'source':SHA,'files':len(manifest),'output':str(OUT),'bytes':sum(m['bytes'] for m in manifest)}))
