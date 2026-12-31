"""Bounded downloads to immutable local asset packs. No editor, shell or remote URLs as inputs."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request

RES = ('1k','2k','4k','8k')
MAPS = ('diff','rough','nor_gl','disp','metal','ao')
MAX = 512*1024*1024
AGENT = 'OrigenTechnologies-OrigenMCP/0.34.0 (local asset review)'
API = 'api.polyhaven.com'
CDN = 'dl.polyhaven.org'


def unique(pairs):
    if len(dict(pairs))!=len(pairs):raise ValueError("Duplicate metadata")
    return dict(pairs)


def valid_key(asset,kind,res):
    if (not re.fullmatch('[a-z0-9_]{1,96}',asset) or res not in RES or
        kind not in ('texture','hdri','model') or
        re.fullmatch('con|nul|prn|aux|com[1-9]|lpt[1-9]',asset)):
        raise ValueError("Invalid asset selection")


def url_guard(url,host):
    p=urlsplit(url)
    if (p.scheme!='https' or p.netloc!=host or p.query or p.fragment
            or not re.fullmatch('/[a-zA-Z0-9_./-]+',p.path) or '..' in p.path or
            any(ord(c)<33 or ord(c)>126 for c in url)):
        raise ValueError("Unapproved asset URL")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):
        raise ValueError("Asset redirect denied")


def fetch(url,host,limit,write,check):
    url_guard(url,host)
    req=Request(url,headers={'User-Agent':AGENT,'Accept-Encoding':'identity'})
    check()
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=25) as r:
        if r.status!=200: raise ValueError("Asset unavailable")
        while True:
            check()
            chunk=r.read(min(limit+1,262144))
            if not chunk:break
            limit-=len(chunk)
            if limit<0:raise ValueError("Download too large")
            write(chunk)


def plan(meta,kind,res):
    files={}
    def add(name,item):
        if (len(files)>=48 or not re.fullmatch('[a-zA-Z0-9_-]{1,140}\\.(png|jpg|jpeg|hdr|exr|gltf|bin)',name)
                or re.fullmatch('con|nul|prn|aux|com[1-9]|lpt[1-9]',Path(name).stem.lower())
                or name.casefold() in {k.casefold() for k in files}):
            raise ValueError("Invalid pack path")
        url_guard(item['url'],CDN)
        if (type(item.get('size')) is not int or not 0<item['size']<=256*1024*1024 or
                not re.fullmatch('[0-9a-fA-F]{32}',str(item.get('md5')))):
            raise ValueError("No valid file integrity metadata")
        files[name]=item
    if kind=='model':
        item=meta['gltf'][res]['gltf']
        add('model.gltf',item)
        for name,part in item.get('include',{}).items():
            if not name.lower().endswith(('.jpg','.jpeg','.png','.bin')):raise ValueError("Unsupported sidecar")
            if name.startswith('textures/'):name=name[len('textures/'):]
            add(name,part)
    else:
        for k in (MAPS if kind=='texture' else ('hdri',)):
            options=meta.get(k,{}).get(res,{})
            choices=('hdr','exr') if k=='hdri' else ('png','jpg','exr')
            fmt=next((x for x in choices if x in options),None)
            if fmt:add(k+'.'+fmt,options[fmt])
        if not any(n.startswith('diff.' if kind=='texture' else 'hdri.') for n in files):
            raise ValueError("Resolution unavailable")
    if sum(p['size'] for p in files.values())>MAX:raise ValueError("Pack too large")
    return files


def safe_gltf(raw,names):
    if len(raw)>8*1024*1024:raise ValueError("Model metadata too large")
    obj=json.loads(raw,object_pairs_hook=unique)
    if obj['asset']['version']!='2.0' or obj.get('extensionsRequired') or obj.get('extensionsUsed'):
        raise ValueError("Only core glTF 2 supported")
    def walk(x):
        if isinstance(x,dict):
            if 'extensions' in x:raise ValueError("External extensions disabled")
            for v in x.values():walk(v)
        elif isinstance(x,list):
            for v in x:walk(v)
    walk(obj)
    for key,ext in [('images',('.png','.jpg','.jpeg')),('buffers',('.bin',))]:
        for part in obj.get(key,[]):
            uri=part.get('uri','')
            if uri.startswith('textures/'):uri=uri[len('textures/'):]
            if uri not in names or not uri.endswith(ext):raise ValueError("Missing or external model file")
            part['uri']=uri
    return json.dumps(obj,allow_nan=False,separators=(',',':')).encode()


def digest(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_nlink!=1 or path.stat().st_size>MAX:
        raise ValueError("Regular local file required")
    with path.open("rb") as f:return hashlib.file_digest(f,'sha256').hexdigest()


def verify(folder,pin):
    folder=Path(folder)
    manifest=folder/'manifest.json'
    if (folder.resolve()!=folder.absolute() or digest(manifest)!=pin or manifest.stat().st_size>65536):
        raise ValueError("Manifest not approved")
    obj=json.loads(manifest.read_bytes(),object_pairs_hook=unique)
    valid_key(obj['asset'],obj['kind'],obj['resolution'])
    files=obj['files']
    if not 1<=len(files)<=48 or set(files)|{'manifest.json'}!={p.name for p in folder.iterdir()}:
        raise ValueError("Unexpected pack members")
    kind=obj['kind']
    stems={Path(n).stem for n in files}
    if kind=='texture' and ('diff' not in stems or not stems.issubset(MAPS) or len(stems)!=len(files)
            or any(Path(n).suffix not in ('.png','.jpg','.exr') for n in files)):
        raise ValueError("Invalid texture pack")
    if kind=='hdri' and (len(files)!=1 or not set(files).issubset({'hdri.exr','hdri.hdr'})):
        raise ValueError("Invalid HDRI")
    if kind=='model' and ('model.gltf' not in files or any(
            n!='model.gltf' and Path(n).suffix not in ('.bin','.jpg','.jpeg','.png') for n in files)):
        raise ValueError("Invalid model pack")
    if len({n.casefold() for n in files})!=len(files):
        raise ValueError("Ambiguous file name")
    for name,sha in files.items():
        if not re.fullmatch('[A-Za-z0-9_-]+[.][a-z0-9]+',name) or digest(folder/name)!=sha:
            raise ValueError("Pack integrity failure")
    if sum((folder/n).stat().st_size for n in files)>MAX:
        raise ValueError("Pack too large")
    if obj['kind']=='model':
        raw=(folder/'model.gltf').read_bytes()
        if safe_gltf(raw,files)!=raw:raise ValueError("Noncanonical model")
    return obj


def download(cache,asset,kind,res,check):
    valid_key(asset,kind,res)
    cache=Path(cache)
    cache.mkdir(mode=0o700,exist_ok=True)
    if cache.resolve()!=cache.absolute():raise ValueError("Private cache required")
    data=bytearray()
    fetch('https://'+API+'/files/'+asset,API,4*1024*1024,data.extend,check)
    files=plan(json.loads(data,object_pairs_hook=unique),kind,res)
    ref=json.dumps({n:[v['url'],v['md5'],v['size']] for n,v in files.items()},sort_keys=True).encode()
    dest=cache/(asset+'-'+kind+'-'+res+'-'+hashlib.sha256(ref).hexdigest()[:20])
    hit=dest.exists()
    if hit:
        verify(dest,digest(dest/'manifest.json'))
    else:
        if sum(p.stat().st_size for p in cache.glob('*/*'))+MAX>4*1024**3:
            raise ValueError("Review local cache capacity")
    staging=Path(tempfile.mkdtemp(dir=cache))
    try:
        for name,part in files.items():
            check()
            path=staging/name
            reuse=hit and name!='model.gltf'
            if reuse:path=dest/name
            else:
                with path.open('xb') as f:fetch(part['url'],CDN,part['size'],f.write,check)
            with path.open('rb') as f:
                if path.stat().st_size!=part['size'] or hashlib.file_digest(f,'md5').hexdigest()!=part['md5'].lower():
                    raise ValueError("Provider checksum mismatch")
            if name=='model.gltf':
                clean=safe_gltf(path.read_bytes(),files)
                if hit and clean!=(dest/name).read_bytes():raise ValueError("Model changed")
                path.write_bytes(clean)
        actual=dest if hit else staging
        manifest=dict(asset=asset,kind=kind,resolution=res,source='https://polyhaven.com/a/'+asset,
                      files={n:digest(actual/n) for n in files})
        raw=json.dumps(manifest,sort_keys=True).encode()
        pin=hashlib.sha256(raw).hexdigest()
        if not hit:(staging/'manifest.json').write_bytes(raw)
        verify(actual,pin)
        check()
        if not hit:os.rename(staging,dest)
        return {**manifest,'pack':dest.name,'sha256':pin,'cache_hit':hit}
    finally:
        if staging.exists():shutil.rmtree(staging)
