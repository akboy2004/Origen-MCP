"""Check an Origen distribution against its embedded manifest without extraction.
For authenticity, obtain expected ZIP SHA256 from a separately trusted channel.
No code execution, installation, network or automatic public approval.
"""
import argparse, hashlib, hmac, json, re, stat, zipfile, unicodedata
from pathlib import Path, PurePosixPath
MAX_FILES=2000;MAX_BYTES=256*1024*1024

_RESERVED = {'CON','PRN','AUX','NUL','CONIN$','CONOUT$'} | {f'{prefix}{n}' for prefix in ('COM','LPT') for n in '123456789¹²³'}

def windows_paths(names):
    # Reject ambiguous extraction names even when verifying on Linux.
    files=set(); directories={}
    for name in names:
        parts=name.split('/')
        if any(not p or p.endswith((' ','.')) or any(c in '<>:\"|?*' for c in p) or p.split('.')[0].rstrip(' ').upper() in _RESERVED for p in parts):
            raise ValueError('Unsafe Windows archive path')
        normalized=tuple(unicodedata.normalize('NFC',p).casefold() for p in parts)
        if normalized in files:raise ValueError('Ambiguous Windows file path')
        files.add(normalized)
        for i in range(1,len(parts)):
            key=normalized[:i]; original=tuple(parts[:i])
            if key in directories and directories[key]!=original:raise ValueError('Ambiguous Windows directory path')
            directories[key]=original
    if files.intersection(directories):raise ValueError('File and directory path collision')

def verify(path,expected=None):
    if expected is not None and not re.fullmatch('[0-9a-fA-F]{64}',expected):raise ValueError('Expected SHA256 must have 64 hexadecimal characters')
    with Path(path).open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if expected is not None and not hmac.compare_digest(digest,expected.lower()):raise ValueError('Distribution digest mismatch')
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>MAX_FILES or sum(i.file_size for i in infos)>MAX_BYTES:raise ValueError('Archive budget exceeded')
        if len(set(n.casefold() for n in names))!=len(names):raise ValueError('Duplicate archive path')
        for i in infos:
            n=i.filename; p=PurePosixPath(n)
            if (i.is_dir() or not n or p.is_absolute() or str(p)!=n or any(x in ('.','..') for x in p.parts) or '\\' in n or ':' in n or any(ord(c)<32 for c in n) or stat.S_ISLNK(i.external_attr>>16) or i.flag_bits&1):raise ValueError('Unsupported archive path or member')
        windows_paths(names)
        def read_manifest(name):
            if name not in names or z.getinfo(name).file_size>1024*1024:
                raise ValueError('Missing or oversized manifest')
            entries={}
            for line in z.read(name).decode('utf-8').splitlines():
                m=re.fullmatch(r'([0-9a-f]{64})  (.+)',line)
                if not m or m[2] in entries:raise ValueError('Invalid manifest')
                entries[m[2]]=m[1]
            if not entries:raise ValueError('Empty manifest')
            return entries
        # Support a flat package or the two-level desktop release. Always cover every member.
        prefix=''
        if 'SHA256SUMS.txt' not in names:
            roots={n.split('/')[0] for n in names}
            if len(roots)!=1 or not re.fullmatch(r'Origen_V[0-9]+',next(iter(roots))):
                raise ValueError('Unknown package layout')
            prefix=next(iter(roots))+'/'
        manifest=prefix+'SHA256SUMS.txt'
        entries={prefix+rel:pin for rel,pin in read_manifest(manifest).items()}
        if prefix:
            nested=prefix+'Core/SHA256SUMS.txt'
            if nested not in entries:raise ValueError('Missing inner manifest')
            for rel,pin in read_manifest(nested).items():
                name=prefix+'Core/'+rel
                if name in entries:raise ValueError('Duplicate coverage')
                entries[name]=pin
        if set(entries)!=set(names)-{manifest}:raise ValueError('Manifest coverage mismatch')
        for name,wanted in entries.items():
            with z.open(name) as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
            if not hmac.compare_digest(actual,wanted):raise ValueError('Member digest mismatch')
        return {'sha256':digest,'files_verified':len(entries),'archive_integrity':'passed','external_digest_matched':expected is not None,'authenticity_note':'Embedded manifest is not an independent signature. Trust the external digest source.','public_release_approved':False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');p.add_argument('--expected-sha256');a=p.parse_args()
    try: print(json.dumps(verify(a.archive,a.expected_sha256),indent=2));return 0
    except (OSError,ValueError,KeyError,RuntimeError,zipfile.BadZipFile):print(json.dumps({'archive_integrity':'failed','public_release_approved':False}));return 2
if __name__=='__main__':raise SystemExit(main())
