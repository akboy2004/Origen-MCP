"""Read-only local inventory. Curated version checks, not an exhaustive vulnerability feed."""
import re, sys, json
from importlib import metadata
from pathlib import Path

OWNER=('mcp','fastmcp','PyJWT','cryptography','httpx','uvicorn','jsonschema','pydantic','referencing')
OPTIONAL=('Pillow','psutil','playwright','pexpect','httpx2')
ADVISORIES={
 'mcp':'https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-fmmv-w9g8-j3gc',
 'PyJWT':'https://github.com/jpadilla/pyjwt/security/advisories/GHSA-r6x4-923q-g947',
 'starlette':'https://github.com/advisories/GHSA-jp82-jpqv-5vv3'
}

def version(name):
    try: return metadata.version(name)
    except metadata.PackageNotFoundError: return None

def release(raw):
    if type(raw) is not str or not re.fullmatch(r'(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}',raw): return None
    return tuple(map(int,raw.split('.')))

def checks(lookup=version):
    jwt=release(lookup('PyJWT'))
    sdk=release(lookup('mcp'))
    star=release(lookup('starlette'))
    return dict(pyjwt_supported=bool(jwt and (2,14,0)<=jwt<(3,0,0)),
                mcp_2_4_1=bool(sdk and sdk==(2,4,1)),
                starlette_minimum=bool(star and star>=(1,3,0)),
                fastmcp_matches_original=lookup('fastmcp')=='4.2.9' and lookup('fastmcp-slim')=='4.2.9')

def require_owner_runtime():
    failed=[name for name,ok in checks().items() if not ok]
    if failed: raise RuntimeError('Owner environment needs review. Run REMOTE_CHECK.cmd. Failed checks: '+', '.join(failed))

def inventory():
    # Follow environment-active edges from the known packages. Do not export file URLs or home paths.
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name as canon
    roots={canon(x) for x in (*OWNER,*OPTIONAL)}
    pending=[(name,'') for name in roots]
    visited=set()
    packages={}
    while pending:
        key,extra=pending.pop()
        if (key,extra) in visited: continue
        visited.add((key,extra))
        item=packages.setdefault(key,dict(name=key,version=version(key),dependencies=set(),incompatible=set()))
        if item['version'] is None: continue
        for raw in metadata.requires(key) or ():
            req=Requirement(raw)
            if req.marker and not req.marker.evaluate({'extra':extra}):continue
            child=canon(req.name)
            item['dependencies'].add(child)
            if req.url or not version(child) or version(child) not in req.specifier:item['incompatible'].add(child)
            pending.extend((child,e) for e in ('',*req.extras))
    for item in packages.values():
        for field in ('dependencies','incompatible'):item[field]=sorted(item[field])
    node=json.loads(Path(__file__).with_name('origen-mcp').joinpath('package.json').read_text())
    return dict(profile='V62 build host only',python=sys.version.split()[0],owner_roots=OWNER,optional_roots=OPTIONAL,
        npm_declared_dependencies=node.get('dependencies',{}),node_gateway=node['version'],
        python_distributions=[packages[key] for key in sorted(packages)],version_checks=checks(),sources=ADVISORIES,
        coverage='Selected advisories. Local metadata only. No integrity or publisher attestation. Missing packages have no resolved graph.',
        public_release_approved=False)

if __name__=='__main__':
    report=inventory()
    print(json.dumps(report,indent=2))
    sys.exit(0 if all(report['version_checks'].values()) and not any(row['incompatible'] for row in report['python_distributions']) and all(version(n) for n in OWNER) else 2)
