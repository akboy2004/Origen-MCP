"""Local-only connectivity configuration planner. Never publishes or starts a tunnel.
Public launch remains a separate, explicitly reviewed host operation.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import uuid

MODES = ('cloudflare-named', 'cloudflare-quick', 'tailscale-serve', 'tailscale-funnel')


def origin(port):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('Invalid loopback port')
    return f'http://127.0.0.1:{port}'


def hostname(value):
    if not isinstance(value, str) or len(value) > 253 or value != value.lower():
        raise ValueError('Use a canonical lowercase ASCII DNS hostname')
    labels = value.split('.')
    if len(labels) < 2 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', x) for x in labels) or not re.search('[a-z]', labels[-1]):
        raise ValueError('Exact DNS hostname required, not a URL or wildcard')
    if labels[-1] in ('localhost', 'local', 'invalid', 'test'):
        raise ValueError('A public DNS hostname is required')
    return value


def file_path(value, private=False):
    p = Path(value)
    if not p.is_absolute() or p.is_symlink():
        raise ValueError('Absolute ordinary file required')
    p = p.resolve(strict=True)
    s = p.stat()
    if not stat.S_ISREG(s.st_mode):
        raise ValueError('Ordinary file required')
    if private and os.name != 'nt' and (s.st_uid != os.getuid() or s.st_mode & 0o077):
        raise ValueError('Credential file must be owner-only')
    return p


def executable(value, expected):
    p = file_path(value)
    if p.name.lower() not in (expected, expected + '.exe') or (os.name == 'nt' and p.suffix.lower() != '.exe'):
        raise ValueError('Select the expected reviewed executable')
    if os.name != 'nt' and not os.access(p, os.X_OK):
        raise ValueError('Executable permission required')
    with p.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    return str(p), digest


def plan(mode, binary, port=8767, *, host=None, tunnel_id=None, credentials=None, config=None):
    if mode not in MODES:
        raise ValueError('Unknown connectivity mode')
    target = origin(port)
    cmd, digest = executable(binary, 'cloudflared' if mode.startswith('cloudflare-') else 'tailscale')
    out = {'mode':mode, 'origin':target, 'executable_sha256':digest,
           'public':mode != 'tailscale-serve', 'activated':False,
           'public_release_approved':False, 'auto_billing':False,
           'operator_review_required':True,
           'preconditions':['Dedicated authenticated MCP HTTP origin; no admin/dashboard/native STDIO listener',
                            'Verify actual OAuth issuer, audience, owner, expiry, revocation and tool authorization',
                            'Review provider account, host ACLs, executable provenance and existing routes',
                            'Run negative authentication and real client acceptance tests; never use public tunnel to bypass release gates']}
    if mode == 'cloudflare-named':
        name = hostname(host)
        ident = str(uuid.UUID(tunnel_id))
        if ident != tunnel_id:
            raise ValueError('Canonical tunnel UUID required')
        cred = file_path(credentials, private=True)
        dest = Path(config)
        if not dest.is_absolute() or dest.suffix.lower() not in ('.yaml', '.yml') or dest.exists() or dest.is_symlink():
            raise ValueError('New absolute .yaml or .yml path required')
        # JSON is valid YAML; no interpolation of credentials, hostname or path into raw YAML.
        out['config_path'] = str(dest)
        out['config'] = {'tunnel':ident, 'credentials-file':str(cred), 'ingress':[
            {'hostname':name,'service':target}, {'service':'http_status:404'}]}
        out['validate_argv'] = [cmd,'tunnel','--config',str(dest),'ingress','validate']
        out['launch_argv'] = [cmd,'tunnel','--config',str(dest),'run',ident]
        out['expected_mcp_url'] = 'https://' + name + '/mcp'
        out['limitations'] = ['Existing Cloudflare-managed domain and locally managed tunnel required',
                              'DNS route and OAuth public base URL must match; do not cache MCP or OAuth routes',
                              'Provider limits and terms apply; never assume large file transfer is unlimited']
    else:
        if any(x is not None for x in (host,tunnel_id,credentials,config)):
            raise ValueError('Named tunnel options are not accepted in this mode')
        if mode == 'cloudflare-quick':
            out['launch_argv'] = [cmd,'tunnel','--url',target]
            out['limitations'] = ['Temporary URL; testing only; no SSE; 200 in-flight request limit',
                                  'Use a dedicated synthetic test origin, not a production modelling server']
        else:
            out['launch_argv'] = [cmd,'serve' if mode == 'tailscale-serve' else 'funnel',str(port)]
            out['limitations'] = (['Private tailnet only; cloud ChatGPT cannot normally reach it directly',
                                   'Review tailnet ACLs and existing Serve/Funnel mappings'] if mode == 'tailscale-serve' else
                                  ['Public internet exposure; beta, provider bandwidth limits and ts.net hostname',
                                   'Review account eligibility, existing Serve/Funnel mappings and OAuth URL'])
    return out


def write_named_config(p):
    if p.get('mode') != 'cloudflare-named':
        raise ValueError('Not a named plan')
    # Reconstruct from the locally selected inputs, not from an arbitrary serialized plan.
    config = p['config']
    target = p['origin']
    if not re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}',target):
        raise ValueError('Invalid origin')
    fresh = plan('cloudflare-named',p['launch_argv'][0],int(target.rsplit(':',1)[1]),
                 host=config['ingress'][0]['hostname'],tunnel_id=config['tunnel'],
                 credentials=config['credentials-file'],config=p['config_path'])
    if fresh != p:
        raise ValueError('Plan or executable changed; recreate locally')
    dest = Path(p['config_path'])
    parent = dest.parent.resolve(strict=True)
    if parent != dest.parent or not parent.is_dir():
        raise ValueError('Use a canonical private configuration directory')
    s = parent.stat()
    if os.name != 'nt' and (s.st_uid != os.getuid() or s.st_mode & 0o077):
        raise ValueError('Configuration directory must be owner-only')
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:
        json.dump(config,f,indent=2)
        f.write('\n')
    return dest


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=MODES); p.add_argument('--binary',required=True)
    p.add_argument('--port',type=int,default=8767); p.add_argument('--host'); p.add_argument('--tunnel-id')
    p.add_argument('--credentials'); p.add_argument('--config'); p.add_argument('--write-config',action='store_true')
    a=p.parse_args(argv)
    try:
        result=plan(a.mode,a.binary,a.port,host=a.host,tunnel_id=a.tunnel_id,credentials=a.credentials,config=a.config)
        if a.write_config: write_named_config(result)
        print(json.dumps(result,indent=2)); return 0
    except (ValueError, TypeError, OSError, AttributeError, KeyError):
        print(json.dumps({'error':'Invalid or changed local connectivity configuration','activated':False})); return 2

if __name__=='__main__': raise SystemExit(main())
