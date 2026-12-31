"""Local, zero-paid-service release evidence collector. Never approves public exposure.
Run in the actual gateway environment. Does not import gateway code, read .env,
print secrets, install dependencies, or start services. Optional pip-audit uses network.
"""
import argparse, hashlib, importlib.metadata as md, json, subprocess, sys
from pathlib import Path

SOURCES=('server.py','bridge_server.py','model_server.py','professional_server.py')
LOCKS=('uv.lock','requirements.lock','requirements.txt','pyproject.toml')
CORE=('fastmcp','mcp','jsonschema','referencing','pip-audit')

def manifest(root):
    entries={}
    for name in SOURCES+LOCKS:
        path=root/name
        if not path.is_file() or path.is_symlink():
            entries[name]={'present':False}; continue
        try:
            with path.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
            entries[name]={'present':True,'sha256':digest,'bytes':path.stat().st_size}
        except OSError: entries[name]={'present':False}
    return entries

def versions():
    result={}
    for name in CORE:
        try: result[name]=md.version(name)
        except md.PackageNotFoundError: result[name]=None
    return result

def audit_dependencies(timeout=180):
    if versions()['pip-audit'] is None:
        return {'status':'not_installed','vulnerabilities':[],'skipped_count':None}
    try:
        p=subprocess.run([sys.executable,'-I','-m','pip_audit','--local','--strict','--format','json','--progress-spinner','off'],capture_output=True,timeout=timeout,check=False)
        result=json.loads(p.stdout)
        deps=result['dependencies'] if isinstance(result,dict) else result
        if not isinstance(deps,list): raise ValueError()
        skipped=sum(bool(d.get('skip_reason')) for d in deps)
        findings=[{'package':d['name'],'version':d['version'],'id':v['id'],'fix_versions':v.get('fix_versions',[])} for d in deps for v in d.get('vulns',[])]
        # No package URLs, exception text, paths or credentials in report.
        status='findings' if findings else ('no_known_findings' if p.returncode==0 and deps and not skipped else 'incomplete')
        return {'status':status,'vulnerabilities':findings,'skipped_count':skipped,'package_count':len(deps)}
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired):
        return {'status':'incomplete','vulnerabilities':[],'skipped_count':None}

def report(root, run_audit=False):
    files=manifest(root); installed=versions()
    return {'source_files':files,'core_versions':installed,
            'base_source_available':all(files[n]['present'] for n in SOURCES),
            'dependency_audit':audit_dependencies() if run_audit else {'status':'not_run'},
            'public_release_approved':False,
            'remaining_manual_checks':['review actual OAuth provider and token verification','verify issuer/audience, expiry, revocation and owner checks with controlled identities','verify state, PKCE and redirect URI binding','test session isolation and bearer token replay behavior','isolate existing arbitrary-code Blender tool','verify native results with actual SDK and client','verify Windows and public origin security']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent);p.add_argument('--audit-dependencies',action='store_true',help='Use already-installed pip-audit; network required.');a=p.parse_args()
    r=report(a.root,a.audit_dependencies); print(json.dumps(r,indent=2)); return 2 # manual release gate always open
if __name__=='__main__': raise SystemExit(main())
