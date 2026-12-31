"""Opt-in cross-request/restart task polling for explicitly reviewed durable upstreams.
Host-only API, not a protocol endpoint. Never replays tools or task mutations.
"""
import asyncio, hashlib, hmac, json, os, re, tempfile, time, uuid
from pathlib import Path
from credential_vault import _crypto, _private
from host_supervisor import local_lock
from protocol_extensions import ExtensionGateway, _TaskScope, _identifier, VERSION, TASK_EXTENSION, TERMINAL
from universal_router import RouteDenied, RouteFailure, RouteBusy, _field, _json_bytes

MAGIC=b'ORIGENREMOTE\x01'
ID=re.compile(r'[0-9a-f]{32}\Z')

class TaskRecovery:
    def __init__(self, gateway, directory, key, *, upstream_epoch, durable_upstream_reviewed=False, ttl=86400, capacity=128):
        if not isinstance(gateway,ExtensionGateway) or durable_upstream_reviewed is not True or not _identifier(upstream_epoch):
            raise ValueError('Reviewed durable upstream and stable identity epoch required')
        if not isinstance(key,bytes) or len(key)!=32 or type(ttl) is not int or not 1<=ttl<=604800 or type(capacity) is not int or not 1<=capacity<=4096:
            raise ValueError('Invalid private recovery settings')
        self.g=gateway; self.path=_private(Path(directory).absolute(),True); self.ttl=ttl; self.capacity=capacity
        self.binding=[gateway.route.server_id,*gateway.digests,upstream_epoch,VERSION]
        self.aead=_crypto()[0](hmac.digest(key,b'origen-remote-recovery-v1','sha256'))
        self.owner_key=hmac.digest(key,b'origen-remote-owner-v1','sha256')
        self.lockpath=self.path/'recovery.lock'; self.closed=False
        if self.lockpath.is_symlink(): raise ValueError('Invalid lock')
        fd=os.open(self.lockpath,os.O_CREAT|os.O_APPEND|os.O_WRONLY,0o600); os.close(fd); _private(self.lockpath)
        self.lock=local_lock(self.lockpath); self.lock.__enter__()
    def __enter__(self): return self
    def __exit__(self,*_): self.close()
    def close(self):
        if not self.closed:
            self.closed=True; self.lock.__exit__(None,None,None)
    def _check(self):
        if self.closed: raise RouteDenied('Recovery unavailable')
        self.g._review()
    def _owner(self,identity):
        return hmac.digest(self.owner_key,json.dumps(identity,separators=(',',':')).encode(),'sha256').hex()
    def _file(self,handle):
        if not isinstance(handle,str) or not ID.fullmatch(handle): raise RouteDenied('Recovery unavailable')
        return self.path/(handle+'.remote')
    def _read(self,handle):
        self._check()
        try:
            f=_private(self._file(handle))
            with f.open('rb') as stream: raw=stream.read(65537)
            n=len(MAGIC)
            if len(raw)>65536 or not raw.startswith(MAGIC): raise ValueError
            rec=json.loads(self.aead.decrypt(raw[n:n+12],raw[n+12:],MAGIC+handle.encode()))
            if rec['id']!=handle or rec['binding']!=self.binding or rec['expires']<=time.time(): raise ValueError
            return rec
        except Exception: raise RouteDenied('Recovery unavailable') from None
    def _write(self,rec):
        raw=json.dumps(rec,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
        nonce=os.urandom(12); dest=self._file(rec['id']); blob=MAGIC+nonce+self.aead.encrypt(nonce,raw,MAGIC+rec['id'].encode())
        if len(blob)>65536: raise RouteFailure('Recovery record exceeds budget')
        fd,tmp=tempfile.mkstemp(prefix='.remote-',dir=self.path)
        try:
            with os.fdopen(fd,'wb') as f: f.write(blob); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,dest)
            if os.name!='nt':
                fd=os.open(self.path,os.O_RDONLY)
                try: os.fsync(fd)
                finally: os.close(fd)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
    async def remember(self,scope):
        self._check()
        if not isinstance(scope,_TaskScope) or scope.g is not self.g: raise RouteDenied('Recovery unavailable')
        await scope._check(); self._check()
        access=self.g.security._active[scope.h].access
        # Capture only an actual returned task ID from an authorized live scope.
        owner=self._owner(access.identity)
        files=list(self.path.glob('*.remote'))
        for f in files:
            try: rec=self._read(f.stem)
            except RouteDenied: continue
            if rec['owner']==owner and rec['tool']==scope.name and rec['upstream_task']==scope.task_id: return rec['id']
        if len(files)>=self.capacity: raise RouteBusy('Recovery storage full; local operator cleanup required')
        handle=uuid.uuid4().hex
        self._write(dict(id=handle,owner=owner,binding=self.binding,tool=scope.name,upstream_task=scope.task_id,expires=time.time()+self.ttl))
        return handle
    async def poll(self,verify,handle,*,protocol,extensions,dispatch):
        if protocol!=VERSION or TASK_EXTENSION not in extensions or not callable(dispatch): raise RouteDenied('Recovery unavailable')
        rec=self._read(handle)
        if not self.g.route.permits(rec['tool']): raise RouteDenied('Recovery unavailable')
        def owner_check(access):
            return hmac.compare_digest(self._owner(access.identity),rec['owner'])
        # Check the owner on the actual admitted request before connecting.
        # The security request itself pins the identity and credential throughout.
        async with self.g._scope(verify,'call',rec['tool'],owner_check=owner_check) as (h,s):
            self._check(); self._read(handle)
            out=await dispatch(s,'tasks/get',{'taskId':rec['upstream_task']})
            _json_bytes(out,self.g.route.max_result_bytes)
            await self.g._check(h,'call',rec['tool']); self._read(handle)
            if _field(out,'taskId','task_id')!=rec['upstream_task'] or _field(out,'resultType','result_type')!='complete' or _field(out,'status') not in TERMINAL|{'working','input_required'}:
                raise RouteFailure('Invalid task response')
            return out
    async def forget(self,verify,handle):
        rec=self._read(handle)
        async with self.g.security.request(verify) as h:
            a=self.g.security._active[h].access
            if not hmac.compare_digest(self._owner(a.identity),rec['owner']): raise RouteDenied('Recovery unavailable')
            await self.g._check(h,'call',rec['tool']); self._read(handle); self._file(handle).unlink()
