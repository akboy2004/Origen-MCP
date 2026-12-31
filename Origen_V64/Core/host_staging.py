"""Prepare separate local baseline/candidate source copies; never execute or replace a gateway.
Copies explicit source names only; local source may contain secrets. Do not share staging directories.
"""
from __future__ import annotations
import argparse, ast, hashlib, json, os, stat, sys
from pathlib import Path

BASE = ('server.py','bridge_server.py','model_server.py','professional_server.py')
SUPPORT = ('security_core.py','schema_worker.py','executable_policy.py','tool_policy.py','workload_profile.py','result_fidelity.py')
MAX_SOURCE = 8 * 1024 * 1024

def is_link(p):
    return p.is_symlink() or bool(getattr(p.lstat(),'st_file_attributes',0) & 0x400)

def safe_file(root,name):
    p=root/name
    if is_link(p) or not stat.S_ISREG(p.lstat().st_mode):
        raise ValueError('Expected ordinary source file')
    with p.open('rb') as f:
        data=f.read(MAX_SOURCE+1)
    if len(data)>MAX_SOURCE: raise ValueError('Source exceeds staging budget')
    return data

def sha(data): return hashlib.sha256(data).hexdigest()

def contracts(data):
    tree=ast.parse(data)
    result={}
    for node in tree.body:
        if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)): continue
        for dec in node.decorator_list:
            target=dec.func if isinstance(dec,ast.Call) else dec
            if isinstance(target,ast.Attribute) and target.attr=='tool' and isinstance(target.value,ast.Name) and target.value.id=='mcp':
                if node.name in result: raise ValueError('Duplicate tool definition')
                result[node.name]={'signature':ast.dump(node.args,include_attributes=False), 'return':ast.dump(node.returns,include_attributes=False) if node.returns else None, 'async':isinstance(node,ast.AsyncFunctionDef)}
                break
    return result

def compare_contracts(a,b):
    a,b=contracts(a),contracts(b)
    return {'baseline_tools':sorted(a),'candidate_tools':sorted(b),'missing_tools':sorted(a.keys()-b.keys()),'added_tools':sorted(b.keys()-a.keys()),'changed_signatures':sorted(k for k in a.keys()&b.keys() if a[k]!=b[k]),'static_only':True}

def prepare(root,dest,package):
    root=Path(root).resolve(strict=True); package=Path(package).resolve(strict=True)
    # Refuse staging inside original or package, and refuse existing destination.
    requested=Path(dest).absolute()
    if os.path.lexists(requested): raise ValueError('Destination must not exist')
    parent=requested.parent.resolve(strict=True); dest=parent/requested.name
    if dest==root or root in dest.parents or dest in root.parents or dest==package or package in dest.parents or dest in package.parents:
        raise ValueError('Choose an independent staging directory')
    old={n:safe_file(root,n) for n in BASE}
    # Some working installations already have support modules. Keep their baseline copies too.
    for n in SUPPORT:
        if os.path.lexists(root/n): old[n]=safe_file(root,n)
    new={n:safe_file(package,n) for n in ('professional_server.py',)+SUPPORT}
    candidate={**old,**new}
    parity=compare_contracts(old['professional_server.py'],candidate['professional_server.py'])
    # Refuse silent loss of public tool signature; report only names, never source or defaults.
    if parity['missing_tools'] or parity['changed_signatures']:
        return {'status':'contract_review_required','contracts':parity,'staged':False,'public_release_approved':False}
    # Create only a fresh destination; never delete or overwrite existing files even on failure.
    dest.mkdir(mode=0o700,exist_ok=False)
    for label,files in [('baseline',old),('candidate',candidate)]:
        sub=dest/label; sub.mkdir(mode=0o700)
        for n,data in files.items():
            with (sub/n).open('xb') as f: f.write(data)
            if sha((sub/n).read_bytes())!=sha(data): raise OSError('Staged copy integrity failed')
    report={'status':'staged_not_started','staged':True,'contracts':parity,
            'baseline_hashes':{n:sha(d) for n,d in old.items()},'candidate_hashes':{n:sha(d) for n,d in candidate.items()},
            'original_unchanged_at_check':all(sha(safe_file(root,n))==sha(d) for n,d in old.items()),
            'public_release_approved':False,'warning':'Local copies may contain embedded secrets. Never upload. Review imports, configuration, OAuth URLs and port before running. Both copies may still use original port.'}
    with (dest/'STAGING_REPORT.json').open('x',encoding='utf-8') as f: json.dump(report,f,indent=2)
    return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--destination',type=Path,required=True)
    a=p.parse_args(argv)
    try:
        r=prepare(a.root,a.destination,Path(__file__).resolve().parent);print(json.dumps(r,indent=2));return 0 if r['staged'] and r['original_unchanged_at_check'] else 2
    except (OSError,ValueError,SyntaxError,RecursionError):
        print('Staging refused or incomplete; original was not written. Inspect local paths and any newly created staging directory.',file=sys.stderr);return 2
if __name__=='__main__': raise SystemExit(main())
