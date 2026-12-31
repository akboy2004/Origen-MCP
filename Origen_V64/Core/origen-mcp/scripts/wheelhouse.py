#!/usr/bin/env python3
"""Review and install a restricted, explicitly approved offline Python wheelhouse.
No network, source distributions, builds, startup hooks or installed code execution.
Run with a trusted Python interpreter, e.g. python -I scripts/wheelhouse.py ... .
"""
import argparse
import base64
import csv
import email.parser
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

MAX_WHEEL = 16 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
NAME = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}"
VERSION = r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){1,3}"
SHA = re.compile(r"[0-9a-f]{64}\Z")
DEPENDENCY = re.compile(NAME + r"(?:\s*\(?\s*(?:==|!=|<=|>=|<|>|~=)\s*" + VERSION + r"(?:\s*,\s*(?:==|!=|<=|>=|<|>|~=)\s*" + VERSION + r")*\s*\)?)?\Z")


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def regular(file, limit):
    st = file.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
        raise ValueError("Expected bounded regular file")
    with file.open("rb") as f:
        actual = os.fstat(f.fileno())
        if not stat.S_ISREG(actual.st_mode) or (st.st_dev, st.st_ino) != (actual.st_dev, actual.st_ino):
            raise ValueError("File changed while opening")
        data = f.read(limit + 1)
        if len(data) != actual.st_size or len(data) > limit:
            raise ValueError("File changed while reading")
        return data


def safe_path(name):
    return (len(name) <= 240 and all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", s)
            and not s.endswith('.') and not re.match(r"(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", s)
            for s in name.split('/')))


def inspect_wheel(data, name, version):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files = z.infolist()
        if not files or len(files) > 512:
            raise ValueError("Wheel file count limit")
        seen = set()
        prefixes = {}
        total = 0
        metadata = []
        for entry in files:
            p = entry.filename
            if not safe_path(p) or p.lower() in seen or entry.is_dir():
                raise ValueError("Unsafe or duplicate wheel path")
            seen.add(p.lower())
            parts = p.split('/')
            for i in range(1, len(parts) + 1):
                prefix = '/'.join(parts[:i])
                if prefixes.setdefault(prefix.lower(), prefix) != prefix:
                    raise ValueError("Wheel case collision")
            mode = entry.external_attr >> 16
            if stat.S_IFMT(mode) not in (0, stat.S_IFREG) or entry.flag_bits & 1:
                raise ValueError("Wheel links, special files and encryption unsupported")
            low = p.lower()
            if any(x.lower().endswith('.data') for x in parts) or low.endswith(('.pth', '.so', '.pyd', '.dll', '.dylib', '.exe', '.pyc', '.wasm')) or parts[-1].lower() in ('sitecustomize.py', 'usercustomize.py'):
                raise ValueError("Native binaries, startup hooks and .data payloads unsupported")
            total += entry.file_size
            if total > MAX_TOTAL or entry.file_size > MAX_WHEEL:
                raise ValueError("Wheel expansion limit")
            if len(parts) == 2 and parts[0].endswith('.dist-info') and parts[1] == 'METADATA':
                metadata.append(p)
        if any('/'.join(p.split('/')[:i]) in seen for p in seen for i in range(1,len(p.split('/')))):
            raise ValueError("Wheel file/directory collision")
        if len(metadata) != 1:
            raise ValueError("Expected exactly one METADATA file")
        root = metadata[0].split('/')[0]
        if root.lower() != (normalize(name).replace('-', '_') + '-' + version + '.dist-info').lower():
            raise ValueError("Wheel metadata directory identity mismatch")
        if sum(x.endswith('.dist-info') for x in {e.filename.split('/')[0] for e in files}) != 1:
            raise ValueError("Multiple metadata directories unsupported")
        wheel = email.parser.BytesParser().parsebytes(z.read(root+'/WHEEL'))
        if wheel.get('Root-Is-Purelib','').lower() != 'true' or wheel.get_all('Tag') != ['py3-none-any']:
            raise ValueError("Only pure py3-none-any wheels supported")
        record = root+'/RECORD'
        actual = {e.filename for e in files}
        if record not in actual or root+'/entry_points.txt' in actual:
            raise ValueError("Wheel RECORD required; generated entry points unsupported")
        listed = set()
        for row in csv.reader(io.StringIO(z.read(record).decode('utf8'), newline='')):
            if len(row)!=3 or row[0] not in actual or row[0] in listed:
                raise ValueError("Unsafe or duplicate wheel RECORD entry")
            listed.add(row[0])
            if row[0] == record:
                if row[1] or row[2]:
                    raise ValueError("Invalid RECORD self entry")
            else:
                payload=z.read(row[0])
                expected='sha256='+base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode().rstrip('=')
                if row[1]!=expected or row[2]!=str(len(payload)):
                    raise ValueError("Wheel RECORD payload mismatch")
        if listed!=actual:
            raise ValueError("Incomplete wheel RECORD")
        meta = email.parser.BytesParser().parsebytes(z.read(metadata[0]))
        if len(meta.get_all('Name', [])) != 1 or len(meta.get_all('Version', [])) != 1 or normalize(meta['Name']) != normalize(name) or meta['Version'] != version:
            raise ValueError("Wheel package identity mismatch")
        dependencies = meta.get_all('Requires-Dist', [])
        if len(dependencies)>64 or any(not DEPENDENCY.fullmatch(x) for x in dependencies):
            raise ValueError("Direct URLs, markers, extras or complex dependency specifications unsupported")
        if z.testzip() is not None:
            raise ValueError("Wheel CRC mismatch")
        return dependencies, total, actual


def review(manifest):
    raw = regular(manifest, 1024*1024)
    m = json.loads(raw)
    if not isinstance(m, dict) or m.get('version') != 1 or not isinstance(m.get('wheels'), list) or not 1 <= len(m['wheels']) <= 32:
        raise ValueError("Invalid wheelhouse manifest")
    packages = []
    names = set()
    filenames = set()
    expanded = compressed = 0
    paths = set()
    prefixes = {}
    for p in m['wheels']:
        if not isinstance(p, dict) or not all(isinstance(p.get(k),str) for k in ('name','version','file','sha256')):
            raise ValueError("Invalid wheel manifest entry")
        name, version, filename, sha = (p[k] for k in ('name','version','file','sha256'))
        if not re.fullmatch(NAME,name) or not re.fullmatch(VERSION,version) or not SHA.fullmatch(sha) or not safe_path(filename) or '/' in filename or filename.lower() != (normalize(name).replace('-','_')+'-'+version+'-py3-none-any.whl').lower():
            raise ValueError("Invalid wheel identity, filename or checksum")
        if normalize(name) in names or filename.lower() in filenames:
            raise ValueError("Duplicate package or wheel")
        names.add(normalize(name)); filenames.add(filename.lower())
        data = regular(manifest.parent/filename, MAX_WHEEL)
        compressed += len(data)
        if compressed > MAX_TOTAL or digest(data) != sha:
            raise ValueError("Wheel checksum mismatch or compressed size limit")
        deps, size, files = inspect_wheel(data,name,version)
        for file in files:
            if file.lower() in paths:
                raise ValueError("Cross-wheel file collision")
            paths.add(file.lower())
            parts=file.split('/')
            for i in range(1,len(parts)+1):
                prefix='/'.join(parts[:i])
                if prefixes.setdefault(prefix.lower(),prefix)!=prefix:
                    raise ValueError("Cross-wheel case collision")
        expanded += size
        if expanded > MAX_TOTAL:
            raise ValueError("Total wheel expansion limit")
        packages.append((p,data,deps))
    if any('/'.join(p.split('/')[:i]) in paths for p in paths for i in range(1,len(p.split('/')))):
        raise ValueError("Cross-wheel file/directory collision")
    for _,_,deps in packages:
        for dep in deps:
            if normalize(re.match(NAME,dep).group()) not in names:
                raise ValueError("Missing reviewed wheel for dependency")
    result = {'reviewDigest':digest(raw),'packages':[{'name':p['name'],'version':p['version'],'dependencies':deps} for p,_,deps in packages], 'expandedBytes':expanded,'networkUsed':False,'installedCodeExecuted':False,'status':'reviewed'}
    return result, packages


def install(manifest, output, expected):
    result, packages = review(manifest)
    if not SHA.fullmatch(expected) or result['reviewDigest'] != expected:
        raise ValueError("Manifest changed since review")
    output = output.absolute()
    # Reserve a new output directory; never merge with an existing environment.
    output.mkdir(mode=0o700,parents=False,exist_ok=False)
    try:
        with tempfile.TemporaryDirectory(prefix='origen-wheel-') as temp:
            root = Path(temp)
            wheel_dir = root/'wheels'; wheel_dir.mkdir()
            lines = []
            for p,data,_ in packages:
                (wheel_dir/p['file']).write_bytes(data)
                lines.append(f"{p['name']}=={p['version']} --hash=sha256:{p['sha256']}")
            req = root/'requirements.txt'; req.write_text('\n'.join(lines)+'\n',encoding='utf8')
            env = {k:v for k,v in os.environ.items() if not k.upper().startswith(('PIP_','PYTHON'))}
            env['PIP_CONFIG_FILE']=os.devnull
            # Pip resolves versions offline; every input wheel is hash-locked, no builds allowed.
            subprocess.run([sys.executable,'-I','-m','pip','--isolated','--disable-pip-version-check','--no-input','install','--no-index','--no-cache-dir','--require-hashes','--only-binary=:all:','--no-compile','--find-links',str(wheel_dir),'--target',str(output),'-r',str(req)],env=env,cwd=root,stdin=subprocess.DEVNULL,stdout=sys.stderr,stderr=sys.stderr,timeout=120,check=True)
        result.update(status='installed', output=str(output))
        return result
    except BaseException:
        shutil.rmtree(output,ignore_errors=True)
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    r=sub.add_parser('inspect'); r.add_argument('manifest',type=Path)
    i=sub.add_parser('install'); i.add_argument('manifest',type=Path); i.add_argument('output',type=Path); i.add_argument('digest'); i.add_argument('--reviewed',action='store_true',required=True)
    a=p.parse_args()
    try:
        result=review(a.manifest)[0] if a.cmd=='inspect' else install(a.manifest,a.output,a.digest)
        print(json.dumps(result,indent=2))
    except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
        print(f'Wheelhouse: {e}',file=sys.stderr);sys.exit(1)

if __name__=='__main__':
    main()
