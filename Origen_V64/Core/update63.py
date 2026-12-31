"""Operator-only, digest-pinned update staging. No remote execution or credential access."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile
from verify_distribution import verify

def stage(archive,expected,parent,minimum=64,version=None):
    parent=Path(parent)
    if not parent.is_absolute() or not parent.is_dir() or parent.resolve()!=parent:
        raise ValueError('Choose an existing absolute local folder.')
    if not re.fullmatch(r'[a-fA-F0-9]{64}',expected):
        raise ValueError('Provide a trusted SHA-256 digest.')
    with tempfile.TemporaryDirectory(dir=parent,prefix='.origen-stage-') as tmp:
        copy=Path(tmp,'candidate.zip')
        if Path(archive).stat().st_size>128*1024**2:
            raise ValueError('Update larger than the archive limit.')
        shutil.copyfile(archive,copy)
        info=verify(copy,expected)
        with zipfile.ZipFile(copy) as z:
            root=z.namelist()[0].split('/')[0]
            match=re.fullmatch(r'Origen_V([1-9][0-9]{1,4})',root)
            if not match or int(match[1])<minimum:
                raise ValueError('Update would downgrade this profile.')
            if version is not None and root!='Origen_V'+str(version):raise ValueError('Unexpected package version.')
            dst=parent/root
            if os.path.lexists(dst):
                raise ValueError('Destination already exists. Preserve the existing release.')
            z.extractall(tmp)
        target=Path(tmp,root)
        if not (target/'Core/launch61.mjs').is_file():
            raise ValueError('Missing desktop launcher.')
        for p in target.rglob('*'):
            if p.is_file():p.chmod(0o600)
            elif p.is_dir():p.chmod(0o700)
        target.chmod(0o700)
        target.rename(dst)
        return dst,info
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive',type=Path)
    cli.add_argument('--sha256',required=True)
    cli.add_argument('--destination',type=Path,required=True)
    cli.add_argument('--version',type=int)
    cli.add_argument('--install',action='store_true',help='Run package checks and register this exact reviewed build for the current account.')
    args=cli.parse_args()
    target,info=stage(args.archive,args.sha256,args.destination,version=args.version)
    print('Verified files',info['files_verified'],'in',target.name,flush=True)
    if args.install:
        launcher=target/'Core/launch61.mjs'
        node=shutil.which('node')
        if not node:raise RuntimeError('Install Node LTS first.')
        env={k:v for k,v in os.environ.items() if k not in ('NODE_OPTIONS','NODE_PATH')}
        for action in ('check','install'):
            subprocess.run([node,str(launcher),action],env=env,check=True,timeout=360,cwd=target)
if __name__=='__main__':main()
