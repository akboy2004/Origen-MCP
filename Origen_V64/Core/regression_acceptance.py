"""Run reviewed bundled unittest modules separately; fail closed on skips/timeouts.
Local synthetic fixtures only. No live gateway imports or public release approval.
Run only after verifying and reviewing the package. Does not install dependencies.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
# Explicit suite; never discover tests from an arbitrary external directory.
MODULES = (
    'test_adapter_contract',
    'test_admin_console',
    'test_adversarial',
    'test_assured_gateway',
    'test_auth_assurance',
    'test_capability_router',
    'test_connectivity',
    'test_defense_gateway',
    'test_durable_tasks',
    'test_failover_session',
    'test_gateway_security',
    'test_guarded_failover',
    'test_host_acceptance',
    'test_host_acceptance_all',
    'test_host_sdk_smoke',
    'test_host_staging',
    'test_host_supervisor',
    'test_integrated_gateway',
    'test_interactive_gateway',
    'test_isolated_python',
    'test_local_progress',
    'test_local_sessions',
    'test_local_sse',
    'test_loopback_mcp_http',
    'test_managed_enrollment',
    'test_managed_server',
    'test_mcp_manager',
    'test_native_local_stdio',
    'test_oauth_access_verifier',
    'test_oauth_metadata',
    'test_persistent_audit',
    'test_persistent_router',
    'test_personal_host',
    'test_protocol_extensions',
    'test_regression_acceptance',
    'test_release_check',
    'test_remote_callbacks',
    'test_result_fidelity',
    'test_sdk_transports',
    'test_secure_interactions',
    'test_security',
    'test_strict_token_json',
    'test_tool_policy',
    'test_universal_router',
    'test_v20',
    'test_v27',
    'test_v29',
    'test_v30',
    'test_v31_safe',
    'test_v35_boundary',
    'test_v37_connectivity',
    'test_v39_verification',
    'test_v46_integration',
    'test_v51_bridge',
    'test_v51_wire',
    'test_v52',
    'test_v55',
    'test_v56',
    'test_v57_hardening',
    'test_v59_security',
    'test_v60',
    'test_v61',
    'test_owner62',
    'test_editors62',
    'test_windows_acceptance',
    'test_wire_acceptance',
    'test_workload_profile',
)


def run_module(name, timeout=30):
    if name not in MODULES or type(timeout) is not int or not 5 <= timeout <= 180:
        raise ValueError('Choose a bundled module and a 5–180 second timeout')
    started = time.monotonic()
    # No inherited application secrets or Python import override variables.
    allowed = {'PATH','SYSTEMROOT','WINDIR','COMSPEC','TEMP','TMP','TMPDIR',
               'USERPROFILE','HOME','LOCALAPPDATA','APPDATA','LANG','LC_ALL'}
    env = {k:v for k,v in os.environ.items() if k.upper() in allowed}
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    args = [sys.executable, '-B', '-E', '-s', '-m', 'unittest', '-q', name]
    kwargs = {'start_new_session':True} if os.name != 'nt' else {'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP}
    p = subprocess.Popen(args, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kwargs)
    try:
        output,_ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        # Local tests may start synthetic subprocesses. On POSIX stop only our group.
        # On Windows kill the test process itself; child containment is NOT certified.
        if os.name != 'nt':
            try: os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        else: p.kill()
        try: p.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            if p.stdout: p.stdout.close()
            p.wait(timeout=3)
        return {'module':name,'status':'timeout','executions':None,'skipped':None,
                'seconds':round(time.monotonic()-started,2)}
    # Parse only final unittest summary; never export arbitrary test logs/tracebacks.
    data=output.decode('utf-8',errors='replace')
    matches=list(re.finditer(r'^Ran (\d+) tests? in [\d.]+s\s*$',data,re.M))
    final=re.search(r'^(OK|FAILED)(?: \(([^\r\n]*)\))?\s*\Z',data,re.M)
    count=int(matches[-1][1]) if matches else None
    skipped=None
    expected_failures=0
    if final:
        match=re.search(r'\bskipped=(\d+)\b',final[2] or '')
        skipped=int(match[1]) if match else 0
        match=re.search(r'\bexpected failures=(\d+)\b',final[2] or '')
        expected_failures=int(match[1]) if match else 0
    status='failed'
    if p.returncode==0 and final and final[1]=='OK' and count:
        status='incomplete' if skipped or final[2] else 'passed'
    return {'module':name,'status':status,'executions':count,'skipped':skipped,
            'expected_failures':expected_failures,'seconds':round(time.monotonic()-started,2)}


def collect(modules=MODULES,timeout=30):
    if not modules or len(set(modules))!=len(modules) or any(m not in MODULES for m in modules):
        raise ValueError('Invalid suite')
    if type(timeout) is not int or not 5<=timeout<=180:raise ValueError('Invalid timeout')
    rows=[]
    for m in modules:
        try: rows.append(run_module(m,timeout))
        except (OSError,subprocess.SubprocessError):
            rows.append({'module':m,'status':'runner_error','executions':None,'skipped':None})
    unlisted=sorted({f.stem for f in ROOT.glob('test*.py')}-set(MODULES))
    full=set(modules)==set(MODULES) and not unlisted
    return {'schema_version':1,'profile':'bundled local synthetic fixtures',
            'unlisted_modules':unlisted,'full_suite_selected':full,'modules':rows,
            'successful_module_executions':sum(r['executions']-r['skipped']-r.get('expected_failures',0) for r in rows if r['status'] in ('passed','incomplete')),
            'all_selected_modules_passed':all(r['status']=='passed' for r in rows),
            'full_regression_passed':full and all(r['status']=='passed' for r in rows),
            'public_release_approved':False,
            'limitations':'Not unique tests or live-host certification. Windows child-process containment is not verified.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--module',action='append',choices=MODULES)
    p.add_argument('--timeout',type=int,default=30)
    a=p.parse_args()
    r=collect(tuple(a.module) if a.module else MODULES,a.timeout)
    print(json.dumps(r,indent=2))
    return 0 if r['full_regression_passed'] else 2

if __name__=='__main__':raise SystemExit(main())
