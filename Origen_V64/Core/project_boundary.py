"""Local, read-only approved asset broker. POSIX descriptor-relative backend only.
Not a Python/editor sandbox; never use this as a substitute for OS isolation.
"""
import hashlib
import hmac
import os
import re
import stat
from dataclasses import dataclass
from types import MappingProxyType

class BoundaryDenied(Exception):
    pass

@dataclass(frozen=True)
class Asset:
    relative_path: str
    sha256: str

_ID = re.compile(r'[A-Za-z0-9_-]{1,80}\Z')
_HASH = re.compile(r'[0-9a-f]{64}\Z')

def _parts(path):
    if type(path) is not str or not path or len(path)>4096 or '\\' in path or ':' in path or '\x00' in path:
        raise ValueError('Invalid relative asset path')
    parts=path.split('/')
    if any(p in ('','.','..') for p in parts): raise ValueError('Invalid relative asset path')
    return parts

class ProjectBoundary:
    """Reviewed root and asset manifest supplied by local operator, never remote client.
    One owning thread; close only after calls drain. No Windows fallback.
    """
    def __init__(self, root, assets, *, max_bytes=64*1024*1024):
        if os.name!='posix' or not all(hasattr(os,k) for k in ('O_NOFOLLOW','O_DIRECTORY','O_NONBLOCK')) or os.open not in os.supports_dir_fd:
            raise BoundaryDenied('Descriptor-safe backend unavailable; no fallback')
        if type(max_bytes) is not int or not 1<=max_bytes<=256*1024*1024:
            raise ValueError('Invalid asset size budget')
        if not isinstance(assets,dict) or len(assets)>10000: raise ValueError('Invalid manifest')
        for key, asset in assets.items():
            if type(key) is not str or not _ID.fullmatch(key) or type(asset) is not Asset or type(asset.sha256) is not str or not _HASH.fullmatch(asset.sha256):
                raise ValueError('Invalid asset manifest')
            _parts(asset.relative_path)
        root=os.fspath(root)
        if not isinstance(root,str) or not root.startswith('/') or root=='/' or any(p in ('','.','..') for p in root[1:].split('/')):
            raise ValueError('Absolute dedicated project directory required')
        self._dirflags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
        # Walk from filesystem root, rejecting links in every component.
        fd=os.open('/',self._dirflags)
        try:
            for part in root[1:].split('/'):
                nxt=os.open(part,self._dirflags,dir_fd=fd); os.close(fd); fd=nxt
        except OSError:
            os.close(fd); raise BoundaryDenied('Project root unavailable') from None
        self._root=fd; self._dev=os.fstat(fd).st_dev
        self._assets=MappingProxyType(dict(assets)); self._max=max_bytes
    def close(self):
        if self._root is not None: os.close(self._root); self._root=None
    def __enter__(self): return self
    def __exit__(self,*args): self.close()
    def read(self, asset_id):
        if self._root is None or type(asset_id) is not str or asset_id not in self._assets:
            raise BoundaryDenied('Asset not approved or broker closed')
        a=self._assets[asset_id]; parts=_parts(a.relative_path)
        fd=os.dup(self._root); filefd=None
        try:
            for part in parts[:-1]:
                nxt=os.open(part,self._dirflags,dir_fd=fd); os.close(fd); fd=nxt
                if os.fstat(fd).st_dev!=self._dev: raise BoundaryDenied('Cross-device access denied')
            filefd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=fd)
            before=os.fstat(filefd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_dev!=self._dev or before.st_size>self._max:
                raise BoundaryDenied('Asset type or budget denied')
            with os.fdopen(filefd,'rb') as f:
                filefd=None
                data=f.read(self._max+1)
                after=os.fstat(f.fileno())
            if len(data)>self._max or len(data)!=before.st_size or (before.st_size,before.st_mtime_ns,before.st_ctime_ns,before.st_nlink)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns,after.st_nlink):
                raise BoundaryDenied('Asset changed or exceeded budget')
            if not hmac.compare_digest(hashlib.sha256(data).hexdigest(),a.sha256):
                raise BoundaryDenied('Asset digest differs from reviewed manifest')
            return data
        except OSError:
            raise BoundaryDenied('Asset unavailable or unsafe') from None
        finally:
            if filefd is not None: os.close(filefd)
            os.close(fd)
