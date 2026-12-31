"""Fixed benign Windows Sandbox guest fixture. No real project or credentials.
Reports read-only mapping access and disposable guest scratch write. Run only
inside the reviewed Sandbox configuration staged by windows_acceptance.py.
"""
import errno
import hashlib
import json
import os
from pathlib import Path
import tempfile


def read_only_open(path):
    try:
        fd=os.open(path,os.O_WRONLY|getattr(os,'O_BINARY',0))
    except OSError as e:
        return 'denied' if e.errno in (errno.EACCES,errno.EPERM,errno.EROFS) else 'error'
    else:
        os.close(fd)
        return 'unexpected_write_access'


def checks(input_file, runtime_file, scratch):
    result={}
    for name,path in (('input',input_file),('runtime',runtime_file)):
        try:
            with open(path,'rb') as f: result[name+'_read']=bool(f.read(1))
        except OSError:result[name+'_read']=False
        result[name+'_write_open']=read_only_open(path)
    try:
        with tempfile.TemporaryDirectory(dir=scratch) as d:
            p=Path(d)/'sentinel.txt';p.write_bytes(b'ORIGEN-GUEST-SCRATCH');result['guest_scratch_write']=p.read_bytes()==b'ORIGEN-GUEST-SCRATCH'
    except OSError:result['guest_scratch_write']=False
    return result


def main():
    if os.name!='nt' or Path(__file__).resolve()!=Path(r'C:\OrigenInput\job.py'):
        raise SystemExit('Run only the fixed fixture inside its reviewed Windows Sandbox.')
    r=checks(Path(__file__),Path(r'C:\OrigenRuntime\python.exe'),tempfile.gettempdir())
    expected={'input_read':True,'input_write_open':'denied','runtime_read':True,'runtime_write_open':'denied','guest_scratch_write':True}
    print(json.dumps({'schema':'origen-windows-guest-fixture-v1','fixture_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'checks':r,'guest_mapping_fixture_pass':r==expected,'network_isolation_verified':False,'editor_isolation_verified':False,'public_release_approved':False},indent=2))
    return 0 if r==expected else 2

if __name__=='__main__':raise SystemExit(main())
