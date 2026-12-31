"""V12 local-only MCP configuration review, approval, diagnostics and route construction.
Not an HTTP admin service. Only trusted local operators may use this module.
Approval receipts are not signatures; protect the config and state directory with OS ACLs.
"""
from __future__ import annotations
import argparse, asyncio, hashlib, hmac, html, json, os, re, shutil, sys, tempfile
from pathlib import Path
from dataclasses import dataclass, field
from sdk_transports import HttpConnector, StdioConnector, origin
from universal_router import ServerRoute, _field, _json_bytes
from capability_router import CapabilityGrants
from persistent_router import PoolPolicy

LIMIT=1024*1024
ID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')
ENV=re.compile(r'\$\{env:([A-Za-z_][A-Za-z0-9_]*)\}\Z')
HEADER_REF=re.compile(r'(Bearer )?\$\{env:([A-Za-z_][A-Za-z0-9_]*)\}\Z')
HEX=re.compile(r'[0-9a-f]{64}\Z')

class ConfigError(ValueError): pass

def pairs(items):
    out={}
    for k,v in items:
        if k in out: raise ConfigError('Duplicate JSON key')
        out[k]=v
    return out

def read_json(path):
    try:
        with Path(path).open('rb') as f: raw=f.read(LIMIT+1)
        if len(raw)>LIMIT: raise ConfigError('Configuration exceeds size budget')
        obj=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ConfigError('Non-finite JSON value')))
    except (OSError,UnicodeError,json.JSONDecodeError,RecursionError) as e: raise ConfigError('Cannot read local JSON document') from None
    return obj,hashlib.sha256(raw).hexdigest()

def fields(obj,allowed,required=()):
    if not isinstance(obj,dict) or set(obj)-set(allowed) or not set(required)<=set(obj):
        raise ConfigError('Unsupported or missing configuration fields; review locally')

def string(v,n=8192):
    return isinstance(v,str) and 0<len(v)<=n and not any(ord(c)<32 or ord(c)==127 for c in v)

def names(v,n=8192):
    if not isinstance(v,list) or len(v)>10000 or any(not string(x,n) for x in v) or len(set(v))!=len(v): raise ConfigError('Invalid name list')
    return frozenset(v)

def mapping(v,header=False):
    if not isinstance(v,dict) or len(v)>256: raise ConfigError('Invalid environment/header mapping')
    seen=set()
    for k,val in v.items():
        if not string(k,256) or k.lower() in seen or not isinstance(val,str) or len(val)>8192 or any(ord(c)<32 or ord(c)==127 for c in val): raise ConfigError('Invalid environment/header entry')
        seen.add(k.lower())
        if header and not HEADER_REF.fullmatch(val): raise ConfigError('Headers must use local ${env:NAME} references (optional Bearer prefix)')
        if not header and ('=' in k or (val.startswith('${') and not ENV.fullmatch(val))): raise ConfigError('Invalid environment reference')
        if header and k.lower() in ('host','origin','content-length','transfer-encoding','connection','mcp-session-id','mcp-protocol-version','proxy-authorization','cookie'): raise ConfigError('Forbidden header')
        if header and not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+",k): raise ConfigError('Invalid header name')
    return v

@dataclass(frozen=True)
class Preview:
    digest:str
    servers:dict=field(repr=False)
    def summary(self):
        return {'sha256':self.digest,'servers':[{'id':k,'transport':v['type'],'argument_count':len(v.get('args',[])),'environment_entries':len(v.get('env',{})),'header_entries':len(v.get('headers',{})),'absolute_executable':v['type']!='stdio' or Path(v['command']).is_absolute(),'executable_digest_set':bool(v.get('sha256'))} for k,v in self.servers.items()]}

def preview(path):
    obj,digest=read_json(path); fields(obj,{'mcpServers'},{'mcpServers'})
    if not isinstance(obj['mcpServers'],dict) or not 1<=len(obj['mcpServers'])<=128: raise ConfigError('Expected 1–128 MCP servers')
    servers={}
    for sid,raw in obj['mcpServers'].items():
        if not ID.fullmatch(sid): raise ConfigError('Invalid server identifier')
        if not isinstance(raw,dict): raise ConfigError('Invalid server configuration')
        v=dict(raw); kind=v.get('type','stdio' if 'command' in v else 'streamable-http')
        if kind=='http': kind='streamable-http'
        v['type']=kind
        if kind=='stdio':
            fields(v,{'type','command','args','cwd','env','sha256'},{'command'})
            if not string(v['command']) or not isinstance(v.get('args',[]),list) or len(v.get('args',[]))>512 or any(not isinstance(x,str) or len(x)>32768 or '\0' in x for x in v.get('args',[])): raise ConfigError('Invalid local executable or arguments')
            if 'cwd' in v and (not string(v['cwd']) or not Path(v['cwd']).is_absolute()): raise ConfigError('Working directory must be absolute')
            if 'sha256' in v and (not isinstance(v['sha256'],str) or not HEX.fullmatch(v['sha256'].lower())): raise ConfigError('Invalid executable digest')
            mapping(v.get('env',{}))
        elif kind in ('streamable-http','sse'):
            fields(v,{'type','url','headers'},{'url'}); o=origin(v['url']); mapping(v.get('headers',{}),True)
            if v.get('headers') and o[0]!='https': raise ConfigError('Credentials require HTTPS')
        else: raise ConfigError('Unsupported MCP transport')
        servers[sid]=v
    return Preview(digest,servers)

def policy(path, p):
    obj,_=read_json(path); fields(obj,{'servers'},{'servers'})
    if not isinstance(obj['servers'],dict) or not obj['servers'] or set(obj['servers'])-set(p.servers): raise ConfigError('Policy refers to unknown or no servers')
    for sid,v in obj['servers'].items():
        fields(v,{'all_tools','tools','all_resources','resources','all_templates','templates','all_prompts','prompts','pool','timeout','concurrency','max_result_bytes','max_argument_bytes'})
        for f in ('all_tools','all_resources','all_templates','all_prompts','pool'):
            if f in v and type(v[f]) is not bool: raise ConfigError('Invalid permission flag')
        for f in ('tools','resources','templates','prompts'): names(v.get(f,[]),1024 if f=='tools' else 8192)
        route_args(v); grants(v)
        cfg=p.servers[sid]
        if cfg['type']=='stdio' and not Path(cfg['command']).is_absolute(): raise ConfigError('Resolve executable to an absolute reviewed path before approval')
    return obj['servers']

def route_args(v):
    a={k:v[k] for k in ('timeout','concurrency','max_result_bytes','max_argument_bytes') if k in v}
    a.update(tools=names(v.get('tools',[]),1024),allow_all_tools=v.get('all_tools',False))
    ServerRoute('validation',lambda: None,**a) # no execution
    return a

def grants(v):
    return CapabilityGrants(**{k:names(v.get(k,[])) for k in ('resources','templates','prompts')},**{k:v.get(k,False) for k in ('all_resources','all_templates','all_prompts')})

def atomic(path,obj):
    path=Path(path); path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.receipt-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(obj,f,indent=2,sort_keys=True,allow_nan=False); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def receipt(path):
    r,_=read_json(path); fields(r,{'version','sha256','servers'},{'version','sha256','servers'})
    if type(r['version']) is not int or r['version']!=1 or not isinstance(r['sha256'],str) or not HEX.fullmatch(r['sha256']) or not isinstance(r['servers'],dict): raise ConfigError('Invalid approval receipt')
    return r

def approve(config,policy_path,state,expected):
    p=preview(config)
    if not isinstance(expected,str) or not hmac.compare_digest(expected,p.digest): raise ConfigError('Config changed or review digest does not match')
    chosen=policy(policy_path,p)
    r={'version':1,'sha256':p.digest,'servers':chosen}
    state=Path(state); current=state/'approved.json'; previous=state/'previous.json'
    if current.exists(): atomic(previous,receipt(current))
    atomic(current,r)
    return {'approved':list(chosen),'sha256':p.digest,'executed':False}

def rollback(config,state):
    state=Path(state); p=preview(config); old=receipt(state/'previous.json')
    if not hmac.compare_digest(p.digest,old['sha256']): raise ConfigError('Restore matching reviewed config before rolling back receipt')
    # Re-validate previous policy against restored config.
    validate_receipt(p,old)
    atomic(state/'approved.json',old)
    return {'restored':True,'executed':False}

def validate_receipt(p,r):
    if not hmac.compare_digest(p.digest,r['sha256']): raise ConfigError('Config changed; review and approve again')
    # Validate receipt policy in memory, not via a temporary file.
    chosen=r['servers']
    if not chosen or set(chosen)-set(p.servers): raise ConfigError('Invalid approved servers')
    for sid,v in chosen.items():
        fields(v,{'all_tools','tools','all_resources','resources','all_templates','templates','all_prompts','prompts','pool','timeout','concurrency','max_result_bytes','max_argument_bytes'})
        if any(k in v and type(v[k]) is not bool for k in ('all_tools','all_resources','all_templates','all_prompts','pool')): raise ConfigError('Invalid permission flag')
        route_args(v); grants(v)
        if p.servers[sid]['type']=='stdio' and not Path(p.servers[sid]['command']).is_absolute(): raise ConfigError('Absolute reviewed path required')
    return chosen

def resolve(value,env,header=False):
    m=(HEADER_REF if header else ENV).fullmatch(value)
    if not m: return value
    name=m.group(2 if header else 1)
    if name not in env or not env[name]: raise ConfigError('Required local environment reference is missing')
    return ((m.group(1) or '') if header else '')+env[name]

def build_routes(config,state,*,env=None,only=None):
    """Construct connectors, never start them. Host still MUST supply real auth."""
    p=preview(config); chosen=validate_receipt(p,receipt(Path(state)/'approved.json'))
    if only is not None and only not in chosen: raise ConfigError('Server not locally approved')
    env=os.environ if env is None else env
    routes=[]; caps={}; pools={}
    for sid,v in chosen.items():
        if only is not None and sid!=only: continue
        c=p.servers[sid]
        if c['type']=='stdio':
            conn=StdioConnector(c['command'],tuple(c.get('args',[])),c.get('cwd'),tuple((k,resolve(x,env)) for k,x in c.get('env',{}).items()),c.get('sha256'))
        else: conn=HttpConnector(c['url'],c['type'],tuple((k,resolve(x,env,True)) for k,x in c.get('headers',{}).items()))
        routes.append(ServerRoute(sid,conn,**route_args(v))); caps[sid]=grants(v)
        if v.get('pool'): pools[sid]=PoolPolicy()
    return routes,caps,pools

async def probe(config,state,sid):
    routes,_,_=build_routes(config,state,only=sid); route=routes[0]
    # Explicit local action: initialization and one list call only, never tools/call.
    # Starting a reviewed STDIO executable itself can have side effects.
    async with asyncio.timeout(min(route.timeout,60)):
        async with route.connect() as session:
            page=await session.list_tools(); _json_bytes(page,route.max_result_bytes)
            items=_field(page,'tools'); cursor=_field(page,'nextCursor','next_cursor')
            if not isinstance(items,(list,tuple)): raise ConfigError('Invalid discovery response')
            return {'server':sid,'initialized':True,'first_page_tools':len(items),'more_pages':bool(cursor),'tools_called':False}

def status(config,state):
    p=preview(config); out=p.summary(); out['approval_current']=False
    try:
        r=receipt(Path(state)/'approved.json'); selected=validate_receipt(p,r); out['approval_current']=True
    except (ConfigError,ValueError): selected={}
    for item in out['servers']:
        item['approved']=item['id'] in selected
        item['pool']=selected.get(item['id'],{}).get('pool',False)
    out['public_release_approved']=False
    return out

def dashboard(data):
    rows=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in (s['id'],s['transport'],'Approved' if s['approved'] else 'Review required','Enabled' if s['pool'] else 'Off'))+'</tr>' for s in data['servers'])
    return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>Origen MCP local dashboard</title><style>body{font:16px system-ui;background:#101820;color:#edf4f6;max-width:900px;margin:40px auto;padding:16px}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:12px;border-bottom:1px solid #53616b}small{color:#b6c7d0}</style><h1>Origen MCP</h1><p>Local configuration snapshot · No network listener</p><p>Public deployment: not approved</p><table><thead><tr><th>Server</th><th>Transport</th><th>Review</th><th>Pooling</th></tr></thead><tbody>'+rows+'</tbody></table><p><small>Approval is not a live connection test. No credentials, commands, or URLs are included.</small></p></html>'

def main(argv=None):
    a=argparse.ArgumentParser(description=__doc__); a.add_argument('--config',required=True,type=Path); a.add_argument('--state',required=True,type=Path)
    sub=a.add_subparsers(dest='action',required=True); sub.add_parser('preview'); sub.add_parser('status'); sub.add_parser('dashboard'); sub.add_parser('rollback'); q=sub.add_parser('approve'); q.add_argument('--policy',required=True,type=Path); q.add_argument('--sha256',required=True); q=sub.add_parser('probe'); q.add_argument('server')
    x=a.parse_args(argv)
    try:
        if x.action=='preview': result=preview(x.config).summary()
        elif x.action=='approve': result=approve(x.config,x.policy,x.state,x.sha256)
        elif x.action=='rollback': result=rollback(x.config,x.state)
        elif x.action=='probe': result=asyncio.run(probe(x.config,x.state,x.server))
        elif x.action=='dashboard': print(dashboard(status(x.config,x.state))); return 0
        else: result=status(x.config,x.state)
        print(json.dumps(result,indent=2)); return 0
    except Exception:
        # Do not emit upstream exception strings, local credentials, arguments or URLs.
        print('Operation failed. Review local configuration, approval digest, dependencies and connection.',file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main())
