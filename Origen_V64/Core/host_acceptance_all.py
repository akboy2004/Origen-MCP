"""Collect local acceptance evidence, never approve public release or change gateway."""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from release_check import report
from host_sdk_smoke import run as sdk_run
from security_probe import run as negative_run
from personal_host import validate_loopback_url

async def collect(root, *, audit=False, endpoint=None):
    if endpoint is not None:
        validate_loopback_url(endpoint)
    if not root.is_dir():
        raise ValueError('Gateway root missing')
    host = await asyncio.to_thread(report, root, audit)
    sdk = await sdk_run()
    negative = (await asyncio.to_thread(negative_run, endpoint) if endpoint is not None
                else {'status':'not_run'})
    blockers = []
    if not host['base_source_available']: blockers.append('gateway_source_incomplete')
    if sdk['status'] != 'passed': blockers.append('sdk_smoke_not_passed')
    if host['dependency_audit']['status'] != 'no_known_findings': blockers.append('dependency_audit_not_clear')
    if negative.get('negative_gate_passed') is not True: blockers.append('negative_loopback_gate_not_passed')
    blockers.extend(['actual_oauth_verifier_review','token_revocation_and_session_tests',
                     'windows_process_isolation','real_client_native_output_parity','live_performance_and_public_endpoint_review'])
    return {'schema_version':1, 'host':host, 'sdk':sdk, 'negative_loopback':negative,
            'remaining_blockers':blockers, 'public_release_approved':False,
            'scope':'Local diagnostics only; no installation, source export, credential access or production changes.'}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--audit-dependencies',action='store_true',help='Explicit opt-in to existing pip-audit online lookup')
    p.add_argument('--probe-loopback',help='Explicit approved local staging /mcp endpoint; never public')
    a=p.parse_args(argv)
    try:
        data=asyncio.run(collect(a.root,audit=a.audit_dependencies,endpoint=a.probe_loopback))
        print(json.dumps(data,indent=2,allow_nan=False))
        return 2 # manual release gates always remain open
    except (ValueError,OSError,RuntimeError):
        print('Host check could not run; verify root and local endpoint. No source or credentials printed.',file=sys.stderr)
        return 2

if __name__=='__main__': raise SystemExit(main())
