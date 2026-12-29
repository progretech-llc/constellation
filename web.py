"""Offline-first Flask edition of Constellation's native Bokeh map."""
import csv
import orbit
from contextlib import closing
import io
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
from urllib.parse import urlsplit
from flask import Flask, abort, jsonify, redirect, render_template_string, request, Response, session

EDITION=os.environ.get('CONSTELLATION_EDITION','saas')
ROOT=Path(os.environ.get('CONSTELLATION_STATE_DIR') or Path.home()/'.local/share/progretech-development/pt038-constellation'/EDITION).expanduser().resolve()
ROOT.mkdir(parents=True,exist_ok=True,mode=0o700)
KEY=ROOT/'session.key'
if not KEY.exists():
    with KEY.open('x') as out:out.write(secrets.token_hex(48))
    KEY.chmod(0o600)
app=Flask(__name__)
app.secret_key=KEY.read_text().strip()
app.config['MAX_CONTENT_LENGTH']=1024*1024
DEFAULT=[{'memory_id':'sample-1','author':'progre','project':'Local Constellation','technical_steps':['Created '+str(ROOT/'projects'/'example.txt')], 'evidence':[str(ROOT/'projects'/'example.txt')]}]
(ROOT/'projects').mkdir(exist_ok=True,mode=0o700)
if not (ROOT/'projects'/'example.txt').exists():(ROOT/'projects'/'example.txt').write_text('Synthetic local map input.\n')

def validate(value):
    if isinstance(value,dict):value=value.get('activities',[value])
    if not isinstance(value,list) or not 1<=len(value)<=100:raise ValueError('Use 1–100 activity records.')
    result=[]
    for i,row in enumerate(value):
        if not isinstance(row,dict) or not isinstance(row.get('author'),str) or not row['author'].strip() or len(row['author'])>80:raise ValueError(f'Activity {i+1} needs an author.')
        steps=row.get('technical_steps',[]);evidence=row.get('evidence',[])
        if not isinstance(steps,list) or not isinstance(evidence,list) or any(not isinstance(x,str) or len(x)>2000 for x in steps+evidence):raise ValueError('Steps and evidence must be text arrays.')
        result.append({'memory_id':str(row.get('memory_id',f'activity-{i+1}'))[:100], 'author':row['author'], 'project':str(row.get('project',''))[:200], 'technical_steps':steps[:12], 'evidence':evidence[:12]})
    return result

def db():
    if os.environ.get('CONSTELLATION_HOSTED')=='1':
        import psycopg
        url=os.environ.get('CONSTELLATION_DATABASE_URL')
        if not url:raise RuntimeError('Hosted snapshot database is not configured.')
        conn=psycopg.connect(url,connect_timeout=10)
    else:
        path=ROOT/'sources.sqlite3';conn=sqlite3.connect(path);path.chmod(0o600)
    conn.execute('CREATE TABLE IF NOT EXISTS constellation_sources(owner TEXT PRIMARY KEY, mode TEXT NOT NULL, location TEXT NOT NULL, root_path TEXT NOT NULL, payload TEXT NOT NULL)')
    conn.commit();return conn

def owner():
    session.setdefault('map_id',secrets.token_hex(24))
    return os.environ.get('CONSTELLATION_TENANT_ID','local')+':'+session['map_id']

def current():
    with closing(db()) as conn:row=conn.execute('SELECT mode,location,root_path,payload FROM constellation_sources WHERE owner='+('%s' if os.environ.get('CONSTELLATION_HOSTED')=='1' else '?'),(owner(),)).fetchone()
    return row or ('sample','',str(ROOT/'projects'),'')

def selected():
    payload=current()[3]
    return validate(json.loads(payload)) if payload else DEFAULT

def save(mode,location,root_path,rows):
    marker='%s' if os.environ.get('CONSTELLATION_HOSTED')=='1' else '?'
    with closing(db()) as conn:
        conn.execute('INSERT INTO constellation_sources(owner,mode,location,root_path,payload) VALUES ('+','.join([marker]*5)+') ON CONFLICT(owner) DO UPDATE SET mode=excluded.mode,location=excluded.location,root_path=excluded.root_path,payload=excluded.payload',(owner(),mode,location,root_path,json.dumps(rows)))
        conn.commit()

def upload(file):
    raw=file.read(1024*1024+1)
    if len(raw)>1024*1024:raise ValueError('Source exceeds 1 MiB.')
    if file.filename.lower().endswith('.json'):return validate(json.loads(raw.decode('utf-8-sig')))
    if file.filename.lower().endswith('.csv'):
        records=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),strict=True))
        if not records or set(records[0])!={'author','project','technical_step','evidence'}:raise ValueError('CSV columns: author,project,technical_step,evidence')
        return validate([{'author':r['author'],'project':r['project'],'technical_steps':[r['technical_step']],'evidence':[r['evidence']]} for r in records])
    raise ValueError('Choose JSON or CSV.')

def location_valid(mode,location):
    if mode=='api':
        p=urlsplit(location)
        if p.scheme!='https' or not p.hostname or p.username or p.password or p.fragment:raise ValueError('Use a credential-free HTTPS URL.')
        addrs=socket.getaddrinfo(p.hostname,p.port or 443)
        if not addrs or any(not ipaddress.ip_address(a[4][0]).is_global for a in addrs):raise ValueError('Use a public API host.')
    elif mode=='database':
        if location.startswith('sqlite:////') and os.environ.get('CONSTELLATION_HOSTED')!='1':pass
        elif location.startswith('env:CONSTELLATION_SOURCE_') and location[4:].replace('_','').isalnum():pass
        else:raise ValueError('Use local SQLite path or CONSTELLATION_SOURCE_ environment reference.')
    elif mode not in ('sample','upload'):raise ValueError('Unknown source.')
    return location

def source_rows(payload):
    # PostgreSQL JSON and JSONB arrive decoded. SQLite and text columns do not.
    if isinstance(payload, (str, bytes, bytearray)):
        payload = json.loads(payload)
    return validate(payload)


def refresh(mode,location):
    location_valid(mode,location)
    if mode=='api':
        import requests
        with requests.Session() as client:
            client.trust_env=False
            with client.get(location,timeout=(5,15),allow_redirects=False,stream=True) as r:
                r.raise_for_status();raw=r.raw.read(1024*1024+1)
        if len(raw)>1024*1024:raise ValueError('API source exceeds 1 MiB.')
        return validate(json.loads(raw))
    if mode=='database':
        if location.startswith('sqlite:////'):
            with sqlite3.connect('file:'+location[10:]+'?mode=ro',uri=True) as conn:row=conn.execute('SELECT payload FROM constellation_source LIMIT 1').fetchone()
        else:
            import psycopg
            with psycopg.connect(os.environ[location[4:]],connect_timeout=10) as conn:
                conn.execute('SET TRANSACTION READ ONLY');row=conn.execute('SELECT payload FROM constellation_source LIMIT 1').fetchone()
        if not row:raise ValueError('No source row found.')
        return source_rows(row[0])
    raise ValueError('Choose API or database.')

def render():
    _,_,root_path,_=current()
    workspace=ROOT/'sessions'/session['map_id'];memory=workspace/'memory';memory.mkdir(parents=True,exist_ok=True,mode=0o700)
    (memory/'activities.json').write_text(json.dumps(selected()))
    config={'memory':{'provider':'json','directory':str(memory)},'roots':[{'label':'Workspace','path':root_path}], 'host_name':'Constellation','agents':sorted({r['author'] for r in selected()})[:100], 'native_harness':False,'agent_aliases':{},'unlisted_agent':''}
    cfg=workspace/'sources.json';cfg.write_text(json.dumps(config))
    env=dict(os.environ,CONSTELLATION_CONFIG=str(cfg))
    result=subprocess.run([sys.executable,'-c','from app import _page_html; print(_page_html(refresh_seconds=120, workspace=True)[0])'],cwd=Path(__file__).parent,env=env,capture_output=True,text=True,timeout=45)
    if result.returncode:raise RuntimeError('The selected map could not be rendered.')
    return result.stdout

orbit.register(app, lambda: False)


@app.get('/')
def home():
    # Returning source users and signed requests keep the original map.
    if ('map_id' in session and current()[3]):
        return native_map()
    response = orbit.investigation()
    response.headers['X-Constellation-View'] = 'investigation'
    return response


@app.get('/map')
def native_map():
    owner()
    try:
        response = Response(render(), mimetype='text/html')
    except (RuntimeError, subprocess.TimeoutExpired):
        return ('The selected map could not be rendered. '
                '<a href="/settings">Check Data settings</a> or '
                '<a href="/offline">open the private activity map</a>.', 503)
    response.headers['X-Constellation-Map'] = 'local'
    return response


@app.get('/health')
def health():return jsonify(version=orbit.VERSION,ok=True,source=current()[0])
@app.route('/settings',methods=['GET','POST'])
def settings():
    session.setdefault('csrf',secrets.token_hex(32));error=''
    if request.method=='POST':
        if not secrets.compare_digest(request.form.get('csrf',''),session['csrf']):abort(403)
        origin=request.headers.get('Origin')
        if origin and origin.rstrip('/')!=request.host_url.rstrip('/'):abort(403)
        try:
            mode=request.form.get('mode','');location=request.form.get('location','').strip();root_path=request.form.get('root_path','').strip();action=request.form.get('action','save');location_valid(mode,location)
            if not Path(root_path).is_absolute() or not Path(root_path).is_dir():raise ValueError('Choose an existing absolute directory root.')
            if mode=='sample':rows=DEFAULT
            elif mode=='upload':
                file=request.files.get('file')
                if not file or not file.filename:raise ValueError('Choose a JSON or CSV file.')
                rows=upload(file)
            elif action=='refresh':rows=refresh(mode,location)
            else:rows=selected()
            save(mode,location,root_path,rows);return redirect('/settings',code=303)
        except (ValueError,OSError,sqlite3.Error,KeyError) as exc:error=str(exc)
    mode,location,root_path,_=current()
    return render_template_string('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Constellation settings</title><style>body{font:1rem system-ui;background:#090d13;color:#dce6f3}main{max-width:42rem;margin:3rem auto}label{display:block;margin:1rem 0}input,select,button{font:inherit;padding:.6rem;max-width:100%;box-sizing:border-box}a{color:#90d8c6}p[role=alert]{color:#ffc0c0}</style><main><a href="/map">Back to map</a> · <a href="/offline">Activity provenance map</a><h1>Data source settings</h1><p>Select the reviewed activities and directory root for each map run. The last validated snapshot remains local.</p>{% if error %}<p role="alert">{{error}}</p>{% endif %}<form method="post" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{{csrf}}"><label>Source <select name="mode">{% for key,label in modes %}<option value="{{key}}"{% if key==mode %} selected{% endif %}>{{label}}</option>{% endfor %}</select></label><label>JSON or CSV <input name="file" type="file" accept=".json,.csv"></label><label>API URL or database reference <input name="location" value="{{location}}" size="60"></label><label>Directory root <input name="root_path" value="{{root_path}}" size="60"></label><button name="action" value="save">Save selection</button><button name="action" value="refresh">Refresh source</button></form><p>{{count}} activities in selected snapshot.</p></main>''',csrf=session['csrf'],error=error,mode=mode,location=location,root_path=root_path,count=len(selected()),modes=[('sample','Built-in sample'),('upload','JSON/CSV upload'),('api','HTTPS JSON API'),('database','Database')])
