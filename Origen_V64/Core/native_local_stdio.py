"""Opt-in direct local STDIO launch for fully trusted, reviewed MCPs.
No gateway policy enforcement on individual messages: NEVER expose via a network
or use for an untrusted client. The existing restricted router is unchanged.
"""
from __future__ import annotations
import argparse, os, subprocess, sys
from pathlib import Path
from mcp_manager import preview, receipt, validate_receipt, read_json, build_routes, ConfigError
from sdk_transports import StdioConnector

# Deliberately don't copy unrelated credentials from the parent environment.
BASE_ENV = frozenset(('PATH','SYSTEMROOT','WINDIR','COMSPEC','PATHEXT','TEMP','TMP',
                      'TMPDIR','HOME','USERPROFILE','APPDATA','LOCALAPPDATA','LANG','LC_ALL',
                      'USER','USERNAME','HOMEDRIVE','HOMEPATH','PROGRAMDATA','PROGRAMFILES',
                      'PROGRAMFILES(X86)','SYSTEMDRIVE'))

def prepare(config, state, sid, *, full_local_trust=False, env=None):
    if full_local_trust is not True:
        raise ConfigError('Explicit full local trust required')
    approved = Path(state) / 'approved.json'
    initial = (read_json(config)[1], read_json(approved)[1])
    p = preview(config)
    chosen = validate_receipt(p, receipt(approved))
    if sid not in chosen or p.servers[sid]['type'] != 'stdio':
        raise ConfigError('Only explicitly approved local STDIO servers are eligible')
    if not all(chosen[sid].get(k) is True for k in
               ('all_tools','all_resources','all_templates','all_prompts')):
        raise ConfigError('Restricted routes must use the policy-enforcing gateway')
    if p.digest != initial[0]:
        raise ConfigError('Config changed during review')
    parent = os.environ if env is None else env
    routes, _, _ = build_routes(config, state, only=sid, env=parent)
    c = routes[0].connect
    if not isinstance(c, StdioConnector):
        raise ConfigError('Expected STDIO connector')
    executable = c.executable()
    child_env = {k:v for k,v in parent.items() if k.upper() in BASE_ENV}
    for k,v in c.env:
        if os.name == 'nt':
            child_env = {a:b for a,b in child_env.items() if a.upper()!=k.upper()}
        child_env[k]=v
    if (read_json(config)[1], read_json(approved)[1]) != initial:
        raise ConfigError('Configuration or approval changed; review again')
    return [executable, *c.args], c.cwd, child_env

def launch(config, state, sid, *, full_local_trust=False, env=None):
    command, cwd, child_env = prepare(config,state,sid,full_local_trust=full_local_trust,env=env)
    # No intermediate decoder or encoder; upstream inherits the client's pipe
    # handles. No protocol messages are parsed, logged, filtered or synthesized.
    with subprocess.Popen(command, cwd=cwd, env=child_env, shell=False, close_fds=True) as proc:
        try:
            return proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()
            return 130
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill(); proc.wait()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',required=True); p.add_argument('--state',required=True); p.add_argument('--server',required=True)
    p.add_argument('--full-local-trust',action='store_true',required=True)
    a=p.parse_args(argv)
    try: return launch(a.config,a.state,a.server,full_local_trust=a.full_local_trust)
    except Exception:
        print('Native local launch refused or failed. Review local config and approval.',file=sys.stderr)
        return 2

if __name__=='__main__': raise SystemExit(main())
