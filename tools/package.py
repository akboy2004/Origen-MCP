"""Build the single full desktop archive. Pin the reviewed Core inventory, and verify both manifests."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import re, tempfile, sys

root=Path(__file__).resolve().parents[1]
base=root/'Origen_V64'
dest=root/'docs'/'download'
target=dest/'Origen_MCP_V64.zip'
pinfile=root/'tools/core.sha256'
def digest(p):
    return sha256(p.read_bytes()).hexdigest()

def inventory(folder):
    files={}
    for p in folder.rglob('*'):
        assert not p.is_symlink(),p
        if p.is_file():
            files[p.relative_to(folder).as_posix()]=digest(p)
    return files

def verify(folder):
    files=inventory(folder)
    assert files['Core/SHA256SUMS.txt']==inner, 'Review any Core changes before making a replacement release'
    covered={}
    for prefix in ('','Core/'):
        for row in (folder/prefix/'SHA256SUMS.txt').read_text().splitlines():
            pin,name=row.split('  ',1)
            assert prefix+name not in covered
            covered[prefix+name]=pin
    assert len(files)>=671 and covered=={k:v for k,v in files.items() if k!='SHA256SUMS.txt'}
    return files

outer=sorted([p for p in base.iterdir() if p.is_file() and p.name!='SHA256SUMS.txt']+[base/'Core/SHA256SUMS.txt'])
core=base/'Core'
if '--refresh-core' in sys.argv:
    known=inventory(core)
    assert not any('__pycache__' in n or n.endswith(('.tmp','.log','.sqlite','.pyc')) for n in known)
    (core/'SHA256SUMS.txt').write_bytes(''.join(f'{known[n]}  {n}\n' for n in sorted(known) if n!='SHA256SUMS.txt').encode())
    pinfile.write_text(digest(core/'SHA256SUMS.txt')+'\n')
inner=pinfile.read_text().strip()
assert len(outer)>=26
manifest=base/'SHA256SUMS.txt'
manifest.write_bytes(''.join(f'{digest(p)}  {p.relative_to(base).as_posix()}\n' for p in outer).encode())
files=verify(base)
dest.mkdir(parents=True,exist_ok=True)
with ZipFile(target,'w') as z:
    for name in sorted(files):
        info=ZipInfo(base.name+'/'+name,(2026,12,30,0,0,0))
        info.create_system=3
        info.external_attr=0o100600 << 16
        z.writestr(info,(base/name).read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=9)
with tempfile.TemporaryDirectory() as tmp, ZipFile(target) as z:
    assert z.testzip() is None and len(z.namelist())==len(files)
    z.extractall(tmp)
    assert verify(Path(tmp)/base.name)==files
(dest/'SHA256SUMS.txt').write_bytes(f'{digest(target)}  {target.name}\n'.encode())
i=root/'docs'/'index.html'
html,n=re.subn(r'\d+\.\d+ MiB',f'{target.stat().st_size/1048576:.2f} MiB',i.read_text())
assert n==1
i.write_bytes(html.encode())
print(target.name,target.stat().st_size,'bytes',len(files),'files',digest(target))
print('CRC, both manifests, exact path set and all freshly extracted contents passed.')
js=root/'docs'/'site.js'
s,count=re.subn("hex==='[0-9a-f]{64}'",f"hex==='{digest(target)}'",js.read_text())
assert count==1
s,count=re.subn(r'file.size!==\d+',f'file.size!=={target.stat().st_size}',s)
assert count==1
js.write_bytes(s.encode())

guide=root/'docs'/'connect.html'
s,count=re.subn(r'(?<=data-kind="Expected SHA-256">)[0-9a-f]{64}',digest(target),guide.read_text())
assert count==1
entries=len((core/'SHA256SUMS.txt').read_text().splitlines())
s=re.sub(r'\d+ verified (files|entries)',lambda m:f'{entries} verified '+m[1],s)
guide.write_bytes(s.encode())
