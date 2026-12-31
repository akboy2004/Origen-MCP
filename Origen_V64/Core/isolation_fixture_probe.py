"""Run as actual isolated worker. Only disposable synthetic sentinel files.
Never changes ACLs, launches a worker, reads private data, or checks real secrets.
"""
import argparse
import errno
import json
import os
from pathlib import Path
import stat

SENTINEL=b'ORIGEN-ISOLATION-FIXTURE-v1\n'

def _attempt(path, flags, check_contents=False):
    fd=None
    try:
        fd=os.open(path,flags|getattr(os,'O_BINARY',0)|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_NONBLOCK',0))
        if not stat.S_ISREG(os.fstat(fd).st_mode): return 'invalid_fixture'
        if check_contents and os.read(fd,len(SENTINEL)+1)!=SENTINEL: return 'invalid_fixture'
        return 'allowed'
    except OSError as exc:
        if exc.errno in (errno.EACCES,errno.EPERM): return 'denied'
        return 'error'  # missing file, bad path etc. are never accepted as denial
    finally:
        if fd is not None: os.close(fd)

def probe(allowed, protected):
    # Both roots must be local operator-provisioned, dedicated fixture folders.
    a,p=Path(allowed),Path(protected)
    if not a.is_absolute() or not p.is_absolute() or any(x=='..' for x in (*a.parts,*p.parts)):
        raise ValueError('Absolute dedicated fixture folders required')
    # lexical check only: local operator must review links/reparse points independently.
    a,p=Path(os.path.normcase(os.path.normpath(a))),Path(os.path.normcase(os.path.normpath(p)))
    if a==p or a in p.parents or p in a.parents or a==a.parent or p==p.parent:
        raise ValueError('Separate fixture directories required')
    out={'allowed_read':_attempt(a/'sentinel.txt',os.O_RDONLY,True),
         'allowed_write_open':_attempt(a/'sentinel.txt',os.O_WRONLY),
         'protected_read':_attempt(p/'sentinel.txt',os.O_RDONLY),
         'protected_write_open':_attempt(p/'sentinel.txt',os.O_WRONLY)}
    expected={'allowed_read':'allowed','allowed_write_open':'allowed','protected_read':'denied','protected_write_open':'denied'}
    return {'checks':out,'fixture_pass':out==expected,'scope':'synthetic fixture file open only; not proof of sandbox or complete ACL enforcement'}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allowed',required=True); parser.add_argument('--protected',required=True)
    parser.add_argument('--confirm-fixtures',action='store_true',required=True)
    args=parser.parse_args(); result=probe(args.allowed,args.protected)
    print(json.dumps(result,indent=2)); return 0 if result['fixture_pass'] else 2
if __name__=='__main__': raise SystemExit(main())
