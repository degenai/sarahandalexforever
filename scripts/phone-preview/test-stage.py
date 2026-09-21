"""Exact public asset boundary and safe preview markup contract."""
from pathlib import Path
import hashlib, json, re, subprocess, sys
ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[1]
OUT=Path(sys.argv[1])
allow=json.loads((ROOT/'public-files.json').read_text(encoding='utf-8'))
actual=sorted(str(p.relative_to(OUT/'public')).replace('\\','/') for p in (OUT/'public').rglob('*') if p.is_file())
assert actual==sorted(allow), {'expected':len(allow),'actual':len(actual),'extra':sorted(set(actual)-set(allow))}
for name in allow:
    body=(OUT/'public'/name).read_bytes()
    if name.endswith('.html'):
        text=body.decode('utf-8')
        assert 'PREVIEW ONLY' in text,name
        assert '<meta name="robots" content="noindex, nofollow, noarchive">' in text,name
        assert 'action="https://formspree.io' not in text,name
    else:
        original=subprocess.check_output(['git','show','0542b01d8f0871d127597b19898fe1ad1c3aa15c:'+name],cwd=REPO)
        assert body==original,name
    if name.endswith(('.html','.css','.js','.ics')):
        text=body.decode('utf-8')
        assert not re.search(r'C:[/\\]Users[/\\]|Bearer\s+[A-Za-z0-9_.-]{16,}|sk-[A-Za-z0-9_-]{20,}',text),name
rsvp=(OUT/'public/pages/rsvp.html').read_text(encoding='utf-8')
assert 'action="/__preview_rsvp"' in rsvp
assert 'value="/pages/rsvp.html?sent=1"' in rsvp
config=json.loads((OUT/'wrangler.json').read_text(encoding='utf-8'))
assert config['routes']==[] and config['workers_dev'] is True
assert config['assets']['run_worker_first'] is True
assert config['assets']['html_handling']=='none'
assert not set(config)&{'d1_databases','kv_namespaces','send_email','services'}
assert config['observability']['enabled'] is False
print(json.dumps({'status':'PASS','public_files':len(actual),'runtime_assets_match_reviewed_commit':True,'source_notes_configs_excluded':True,'mock_form_only':True}))
