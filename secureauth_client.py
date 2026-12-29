"""SecureAuth client hook for Flask. Keep application roles/tenants in the application.
Copyright (c) 2026 ProgreTech LLC.
"""
import base64,hashlib,json,re,secrets,time
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,HTTPRedirectHandler,build_opener
from flask import Blueprint,abort,current_app,g,redirect,request,session

class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def install(app,*,client_id,origin,issuer='https://secureauth.progretech.com',on_identity=None,return_path='/',callback_path='/account/callback',prefix='/account',load_identity_in_context=True):
 if type(load_identity_in_context) is not bool:raise ValueError('Explicit context identity mode required')
 for value in (origin,issuer):
  u=urlsplit(value)
  if u.scheme!='https' or not u.netloc or u.path not in ('','/') or u.query or u.fragment or u.username:raise ValueError('Explicit HTTPS origins required')
 if not re.fullmatch('[a-z][a-z0-9-]{1,60}',client_id) or not app.secret_key or len(app.secret_key)<32:raise ValueError('Client identity and strong private session key required')
 callback=origin.rstrip('/')+callback_path;bp=Blueprint('secureauth_client',__name__)
 def call(path,body=None,token=None):
  override=app.config.get('SECUREAUTH_TEST_REQUEST') if app.testing else None
  if override:return override(path,body,token)
  headers={'Accept':'application/json'};data=None
  if body is not None:data=json.dumps(body).encode();headers['Content-Type']='application/json'
  if token:headers['Authorization']='Bearer '+token
  with build_opener(NoRedirect()).open(Request(issuer+path,data=data,headers=headers),timeout=10) as response:
   raw=response.read(65537)
   if len(raw)>65536:raise ValueError('Oversized identity response')
   value=json.loads(raw)
   if not isinstance(value,dict):raise ValueError('Invalid identity response')
   return value
 def canonical():
  if request.host!=urlsplit(origin).netloc:return redirect(origin+request.path,code=302)
 def begin():
  target=canonical()
  if target:return target
  verifier=secrets.token_urlsafe(48);state=secrets.token_urlsafe(32)
  session['secureauth_login']={'state':state,'verifier':verifier,'until':time.time()+900}
  challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
  return redirect(issuer+'/auth/sso/authorize?'+urlencode({'client_id':client_id,'redirect_uri':callback,'state':state,'code_challenge':challenge,'code_challenge_method':'S256'}))
 @bp.get(prefix+'/login')
 def login():return begin()
 @bp.get(callback_path)
 def finish():
  if canonical():abort(400)
  pending=session.pop('secureauth_login',{})
  supplied=request.args.get('state','')
  if not pending or pending.get('until',0)<time.time() or not re.fullmatch('[A-Za-z0-9_-]{43}',supplied) or not secrets.compare_digest(pending.get('state',''),supplied):abort(400)
  code=request.args.get('code','')
  if not re.fullmatch('[A-Za-z0-9_-]{1,256}',code):abort(400)
  try:
   token=call('/auth/sso/token',{'client_id':client_id,'redirect_uri':callback,'code':code,'code_verifier':pending['verifier']})
   access=token.get('access_token','')
   if token.get('token_type')!='Bearer' or not re.fullmatch('[A-Za-z0-9_-]{40,256}',access):raise ValueError('Invalid access token')
   identity=call('/auth/sso/userinfo',token=access)
   if (identity.get('iss')!=issuer or identity.get('aud')!=client_id or identity.get('email_verified') is not True or not isinstance(identity.get('sub'),str) or not 1<=len(identity['sub'])<=200 or not isinstance(identity.get('email'),str) or not 3<=len(identity['email'])<=254 or type(identity.get('session_version')) is not int or identity['session_version']<0 or identity.get('auth_strength') not in ('email-magic-link','email+totp','email+recovery-code')):raise ValueError('Invalid identity claims')
  except Exception:abort(401)
  session.clear();safe={k:identity[k] for k in ('sub','email','email_verified','auth_strength','session_version')}
  session['secureauth_identity']=safe;session['secureauth_until']=int(time.time())+3600
  if on_identity:on_identity(safe)
  return redirect(return_path)
 def identity():
  value=session.get('secureauth_identity')
  if not isinstance(value,dict) or session.get('secureauth_until',0)<time.time():return None
  if hasattr(g,'secureauth_identity'):return g.secureauth_identity
  credential=app.config.get('PROGRETECH_SECURITY_STATUS_TOKEN','')
  if not credential and not app.testing:abort(503)
  try:state=call('/auth/sso/account-status',{'sub':value['sub']},credential)
  except Exception:abort(503)
  if state.get('sub')!=value['sub'] or type(state.get('session_version')) is not int or type(state.get('billing_hold')) is not bool:abort(503)
  if state.get('status')!='active' or state['session_version']!=value['session_version']:
   session.clear();abort(401)
  # A verified account alone does not confer access to a hosted workspace.
  if state['billing_hold']:abort(403)
  g.secureauth_identity=value;return value
 @bp.post(prefix+'/logout')
 def logout():
  supplied=request.form.get('secureauth_csrf','');expected=session.get('secureauth_csrf','')
  if not supplied or not secrets.compare_digest(supplied,expected):abort(400)
  session.clear();return redirect(return_path)
 @app.context_processor
 def context():
  session.setdefault('secureauth_csrf',secrets.token_urlsafe(32))
  return {'secureauth_user':identity() if load_identity_in_context else None,'secureauth_csrf':session['secureauth_csrf']}
 app.register_blueprint(bp)
 app.extensions['secureauth_client']={'begin':begin,'identity':identity,'issuer':issuer,'callback':callback}
 return app.extensions['secureauth_client']
