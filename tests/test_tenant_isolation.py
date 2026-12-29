"""Signed source snapshots and Bokeh render workspaces stay isolated."""
import os
import subprocess
import sys
from pathlib import Path


def test_signed_source_and_render_isolation(tmp_path):
    script = r"""
import base64,hashlib,hmac,io,json,time
from pathlib import Path
from web import app
def signed(tenant,subject):
    payload={'iss':'progretech','aud':'constellation','tenant':tenant,'sub':subject,'exp':int(time.time())+600}
    body=base64.urlsafe_b64encode(json.dumps(payload,separators=(',',':')).encode()).decode().rstrip('=')
    signature=base64.urlsafe_b64encode(hmac.new(b'local-test-secret',('v1.'+body).encode(),hashlib.sha256).digest()).decode().rstrip('=')
    return {'X-Constellation-Identity':'v1.'+body+'.'+signature}
root=Path(__import__('os').environ['CONSTELLATION_STATE_DIR'])
with app.test_client() as client:
    a=signed('tenant-a','same-user')
    b=signed('tenant-b','same-user')
    assert client.get('/settings',headers=a).status_code==200
    with client.session_transaction() as session:csrf=session['csrf']
    scope_a=hashlib.sha256(b'progretech\0tenant-a\0same-user').hexdigest()
    project_root=root/'tenants'/scope_a/'projects'
    rows=[{'memory_id':'a1','author':'private_alpha_author','project':'Private alpha',
           'technical_steps':['Reviewed a private note'],'evidence':[]}]
    result=client.post('/settings',headers=a,data={'csrf':csrf,'action':'save','mode':'upload',
        'root_path':str(project_root),'file':(io.BytesIO(json.dumps(rows).encode()),'activities.json')},
        content_type='multipart/form-data')
    assert result.status_code==303, result.data
    assert b'private_alpha_author' in client.get('/',headers=a).data
    assert b'private_alpha_author' not in client.get('/',headers=b).data
    assert b'cache.put' not in client.get('/sw.js',headers=a).data
    assert client.get('/settings').status_code==401
    assert client.get('/settings',headers={'X-Constellation-Identity':'v1.bad.bad'}).status_code==401
    rejected=client.post('/settings',headers=b,data={'csrf':csrf,'action':'save','mode':'sample',
        'root_path':str(project_root)})
    assert rejected.status_code==200 and b'inside this workspace' in rejected.data
    assert b'private_alpha_author' not in client.get('/',headers=b).data
"""
    env = os.environ.copy()
    env.update(CONSTELLATION_STATE_DIR=str(tmp_path), CONSTELLATION_EDITION='saas',
               CONSTELLATION_HOSTED='0', CONSTELLATION_SIGNED_IDENTITY_SECRET='local-test-secret')
    env.pop('CONSTELLATION_DATABASE_URL', None)
    result = subprocess.run([sys.executable, '-c', script], cwd=Path(__file__).resolve().parents[1],
                            env=env, text=True, capture_output=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    scopes = list((tmp_path / 'tenants').iterdir())
    assert len(scopes) == 2
    assert sum((scope / 'sessions').exists() for scope in scopes) == 2
