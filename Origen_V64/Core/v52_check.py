"""Offline, read-only V52 preflight. Never imports the live bridge or prints secrets."""
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent


def check_files():
    seen=set()
    for line in (ROOT/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        wanted,name=line.split('  ',1)
        item=ROOT/name
        if (not re.fullmatch('[0-9a-f]{64}',wanted) or item.resolve()!=item
                or not item.is_relative_to(ROOT) or name in seen or not item.is_file()):
            raise ValueError('Invalid manifest')
        with item.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=wanted:
                raise ValueError('Changed artifact')
        seen.add(name)
    local={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()
           and not ('__pycache__' in p.parts and p.suffix=='.pyc')}
    return local==seen|{'SHA256SUMS.txt'} and {'gateway_v52.py','studio.py','studio_visual.py','studio_tools.py','setup_v52.mjs','origen-mcp/src/cli.mjs'}<=seen


def version(name):
    try:return metadata.version(name)
    except metadata.PackageNotFoundError:return None


def safe(fn):
    try:return bool(fn())
    except Exception:return False


def protected():
    from private_state import ensure_private
    p=ensure_private(Path(os.environ['ORIGEN_STATE_DIR']))
    return all((p/n).is_file() and not (p/n).is_symlink() for n in ['registry.db','audit.db'])


def pin(name):
    path=Path(os.environ['ORIGEN_'+name+('_PATH' if name!='NODE_CONFIG' else '')])
    if not path.is_absolute() or (os.name=='nt' and len(path.drive)!=2) or not path.is_file() or path.is_symlink():return False
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()==os.environ['ORIGEN_'+name+'_SHA256'].lower()


def report():
    pkgs={name:version(name) for name in ['mcp','fastmcp','PyJWT','httpx','uvicorn','cryptography','jsonschema','pydantic']}
    checks={'python_3_11_or_newer':sys.version_info>=(3,11),
            'package_contents':safe(check_files),
            'fastmcp_matches_original':pkgs['fastmcp']=='4.2.9',
            'packages_present':all(pkgs.values()),'private_state_files':safe(protected),
            'audit_key_format':bool(re.fullmatch('[0-9a-fA-F]{64}',os.getenv('ORIGEN_AUDIT_KEY',''))),
            'owner_oauth_settings_present':all(os.getenv('ORIGEN_'+k) for k in
                ['PUBLIC_URL','GITHUB_CLIENT_ID','GITHUB_CLIENT_SECRET','ALLOWED_USER','ALLOWED_USER_ID'])}
    from dependency60 import checks as dependency_checks
    for name, passed in dependency_checks().items():
        checks[name]=passed and checks.get(name,True)
    if os.getenv('ORIGEN_STUDIO')=='reviewed':
        checks['studio_pillow_present']=bool(version('Pillow'))
    return dict(studio_pillow=version('Pillow'),profile='V64 local preflight',packages=pkgs,checks=checks,
                optional={k.lower()+'_hash_matches':safe(lambda:pin(k)) for k in ['NODE','NODE_CONFIG','UVX']},
                initial_checks_passed=all(checks.values()),public_release_approved=False,
                scope='No runtime, provider, enrollment, editor, VM or external host certification.')


if __name__=='__main__':
    result=report()
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['initial_checks_passed'] else 2)
