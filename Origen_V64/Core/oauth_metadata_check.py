"""Read-only loopback OAuth metadata checks. Never follows discovered URLs or sends tokens.
Supply independently trusted expected public resource and issuer URLs. Not a token audit.
"""
import argparse
import json
import urllib.request
from urllib.parse import urlsplit
from personal_host import NoRedirect, URL, validate_loopback_url

MAX_BYTES = 128 * 1024

def https_url(value, *, issuer=False):
    if not isinstance(value, str) or not value or len(value)>2048 or any(ord(c)<33 or ord(c)>126 for c in value):
        return False
    try:
        u=urlsplit(value)
        return bool(u.scheme=='https' and u.hostname and u.username is None and u.password is None and not u.fragment and (not issuer or not u.query) and '\\' not in value and u.port != 0)
    except ValueError:
        return False


def validate_metadata(prm, asm, resource, issuer):
    if not https_url(resource) or not https_url(issuer, issuer=True):
        raise ValueError('Expected public resource and issuer must be independently configured HTTPS URLs')
    if not isinstance(prm,dict) or not isinstance(asm,dict):
        raise ValueError('Metadata must be JSON objects')
    issuers=prm.get('authorization_servers')
    methods=asm.get('code_challenge_methods_supported')
    checks={
        'resource_exact_match':prm.get('resource')==resource,
        'trusted_issuer_advertised':isinstance(issuers,list) and issuer in issuers and all(https_url(x,issuer=True) for x in issuers),
        'issuer_exact_match':asm.get('issuer')==issuer,
        'authorization_endpoint_https':https_url(asm.get('authorization_endpoint')),
        'token_endpoint_https':https_url(asm.get('token_endpoint')),
        'pkce_s256_advertised':isinstance(methods,list) and 'S256' in methods,
    }
    return {'checks':checks,'metadata_gate_passed':all(checks.values()),'public_release_approved':False,
            'note':'Metadata is not evidence of token validation, PKCE enforcement, redirect binding or session isolation.'}


def read_json(opener,url):
    req=urllib.request.Request(url,headers={'Accept':'application/json','Accept-Encoding':'identity'})
    with opener.open(req,timeout=5) as response:
        if response.status!=200 or response.headers.get_content_type()!='application/json':
            raise ValueError('Unexpected metadata response')
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError('Metadata too large')
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d: raise ValueError('Duplicate metadata key')
            d[k]=v
        return d
    def invalid(_): raise ValueError('Invalid JSON number')
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def run(resource,issuer,url=URL):
    validate_loopback_url(url)
    if not https_url(resource) or not https_url(issuer,issuer=True): raise ValueError('Invalid expected HTTPS identity')
    origin=url.rsplit('/',1)[0]
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        prm=read_json(opener,origin+'/.well-known/oauth-protected-resource/mcp')
        asm=read_json(opener,origin+'/.well-known/oauth-authorization-server')
        return validate_metadata(prm,asm,resource,issuer)
    except (OSError,ValueError,RecursionError):
        return {'metadata_gate_passed':False,'public_release_approved':False,'reason':'Metadata unavailable, invalid, or not served at expected loopback paths; review configuration locally.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--resource',required=True);p.add_argument('--issuer',required=True);p.add_argument('--url',default=URL)
    a=p.parse_args();r=run(a.resource,a.issuer,a.url);print(json.dumps(r,indent=2));raise SystemExit(0 if r['metadata_gate_passed'] else 2)
