"""Opt-in durable tool jobs for a trusted integrated gateway host.
No new remote endpoint, tool advertisement, automatic retry or credential storage.
Single event loop and single process per private job directory.
"""
from __future__ import annotations
import asyncio, hashlib, hmac, json, os, re, tempfile, time, uuid
from pathlib import Path
from credential_vault import _crypto, _private
from host_supervisor import local_lock
from integrated_gateway import IntegratedGateway
from universal_router import RouteDenied, _json_bytes

ID = re.compile(r'[0-9a-f]{32}\Z')
MAGIC = b'ORIGENJOB\x01'
ACTIVE = {'running', 'cancel_requested'}

class TaskError(RuntimeError): pass

class DurableTasks:
    def __init__(self, gateway, directory, key, *, max_active=4, max_records=128,
                 max_result_bytes=64*1024*1024, max_store_bytes=512*1024*1024):
        if not isinstance(gateway, IntegratedGateway): raise ValueError('Trusted integrated gateway required')
        if not isinstance(key, bytes) or len(key)!=32: raise ValueError('Dedicated persistent 32-byte key required')
        if any(type(n) is not int or n<1 for n in (max_active,max_records,max_result_bytes,max_store_bytes)) or max_active>256 or max_records>4096 or max_result_bytes>256*1024*1024 or max_store_bytes>4*1024**3: raise ValueError('Invalid local task budget')
        self.gateway=gateway; self.sec=gateway._security; self.path=_private(Path(directory).absolute(),True)
        self.key=hmac.digest(key,b"origen-job-owner-v1","sha256"); self.aead=_crypto()[0](hmac.digest(key,b"origen-job-encryption-v1","sha256")); self.max_active=max_active; self.max_records=max_records
        self.max_result=max_result_bytes; self.max_store=max_store_bytes; self.running={}; self.closed=False
        lock=self.path/'jobs.lock'
        if lock.is_symlink(): raise TaskError('Invalid job lock')
        fd=os.open(lock,os.O_CREAT|os.O_APPEND|os.O_WRONLY,0o600); os.close(fd); _private(lock)
        self.lock=local_lock(lock); self.lock.__enter__()
        try:
            # Recover only after exclusive lock, never rerun a command whose outcome is unknown.
            for f in self._files():
                rec=self._read(f.stem)
                if rec['state'] in ACTIVE:
                    rec.update(state='interrupted_unknown',updated=time.time()); self._write(rec)
        except BaseException:
            self.lock.__exit__(None,None,None); raise

    def _files(self): return list(self.path.glob('*.job'))
    def _file(self, job):
        if not isinstance(job,str) or not ID.fullmatch(job): raise RouteDenied('Task unavailable')
        return self.path/(job+'.job')
    def _owner(self, identity):
        return hmac.new(self.key,b'owner\0'+json.dumps(identity,separators=(',',':')).encode(),hashlib.sha256).hexdigest()
    def _read(self, job):
        try:
            f=_private(self._file(job));
            if f.stat().st_size>self.max_result+65536: raise ValueError('Oversized record')
            raw=f.read_bytes()
            if not raw.startswith(MAGIC) or len(raw)<len(MAGIC)+28: raise ValueError('Invalid record')
            n=len(MAGIC); data=self.aead.decrypt(raw[n:n+12],raw[n+12:],MAGIC+job.encode())
            rec=json.loads(data)
            if rec['id']!=job: raise ValueError('Wrong record')
            return rec
        except Exception: raise RouteDenied('Task unavailable') from None
    def _write(self, rec):
        raw=json.dumps(rec,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
        if len(raw)>self.max_result+32768: raise TaskError('Complete record exceeds budget')
        job=rec['id']; dest=self._file(job); nonce=os.urandom(12)
        blob=MAGIC+nonce+self.aead.encrypt(nonce,raw,MAGIC+job.encode())
        files=self._files()
        if sum(f.stat().st_size for f in files if f!=dest)+len(blob)>self.max_store: raise TaskError('Task storage full; remove completed tasks')
        fd,tmp=tempfile.mkstemp(prefix='.job-',dir=self.path)
        try:
            with os.fdopen(fd,'wb') as fp: fp.write(blob); fp.flush(); os.fsync(fp.fileno())
            os.replace(tmp,dest)
            if os.name!='nt':
                d=os.open(self.path,os.O_RDONLY)
                try: os.fsync(d)
                finally: os.close(d)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
    def _open(self):
        if self.closed: raise TaskError('Task manager closed')
        self.gateway._check_review()
    async def _check(self, verify, server, tool, *, expected=None):
        self._open()
        async with self.sec.request(verify) as h:
            access=self.sec._active[h].access
            if expected is not None and not hmac.compare_digest(self._owner(access.identity),expected): raise RouteDenied('Task unavailable')
            if not await self.gateway._authorize(h,server,'call',tool): raise RouteDenied('Task unavailable')
            return access
    async def _authorized(self, verify, job):
        self._open(); rec=self._read(job)
        await self._check(verify,rec['server'],rec['tool'],expected=rec['owner'])
        # Re-read after awaits: no stale state on cancellation or completion.
        self._open()
        return self._read(job)
    async def submit(self, verify, server, tool, arguments=None):
        self._open()
        # Trusted verifier must remain usable outside the originating HTTP request.
        if not all(isinstance(x,str) and 0<len(x)<=256 for x in (server,tool)): raise ValueError('Invalid tool route')
        if arguments is not None and not isinstance(arguments,dict): raise ValueError('Invalid arguments')
        _json_bytes(arguments or {},65*1024*1024)
        args=json.loads(json.dumps(arguments or {},ensure_ascii=False,allow_nan=False))
        access=await self._check(verify,server,tool)
        self._open()
        if len(self.running)>=self.max_active or len(self._files())>=self.max_records: raise TaskError('Task capacity reached')
        generation=self.sec._generation[access.identity]
        job=uuid.uuid4().hex; now=time.time()
        rec=dict(id=job,owner=self._owner(access.identity),server=server,tool=tool,state='running',created=now,updated=now)
        self._write(rec)
        async def bound_verify():
            fresh=await self.sec._verify(verify)
            if fresh.identity!=access.identity or fresh.credential_id!=access.credential_id or not fresh.scopes<=access.scopes or self.sec._generation[access.identity]!=generation: raise RouteDenied('Task authorization changed')
            return fresh
        t=asyncio.create_task(self._run(job,bound_verify,server,tool,args)); self.running[job]=t
        def done(task):
            self.running.pop(job,None)
            if not task.cancelled(): task.exception() # retrieve storage errors; record remains recoverable
        t.add_done_callback(done)
        return job
    async def _run(self,job,verify,server,tool,args):
        def finish(state, **extra):
            rec=self._read(job)
            if rec['state'] not in ACTIVE: return
            if rec['state']=='cancel_requested': state='cancelled_unknown'; extra={}
            rec.update(state=state,updated=time.time(),**extra); self._write(rec)
        last_progress=0.0
        async def progress(p,total=None,message=None):
            nonlocal last_progress
            now=time.monotonic()
            if now-last_progress<0.5 and p!=total: return
            rec=self._read(job)
            if rec['state']!='running': return
            # Native operation result is unaffected. Snapshot only numeric progress;
            # arbitrary notification strings are not persisted.
            if type(p) not in (float,int) or (total is not None and type(total) not in (float,int)): return
            import math
            if not math.isfinite(p) or total is not None and not math.isfinite(total): return
            rec.update(progress={'progress':p,'total':total},updated=time.time())
            try: self._write(rec); last_progress=now
            except (TaskError,OSError): pass # a monitoring write must not abort the operation
        try:
            out=await self.gateway.dispatch(verify,'tools/call',{'server_id':server,'name':tool,'arguments':args},progress_callback=progress)
            # Preserve the native MCP JSON envelope, content order, images and metadata.
            value=out.model_dump(mode='json',by_alias=True,exclude_unset=True) if hasattr(out,'model_dump') else out
            if len(json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode())>self.max_result:
                finish('failed_unknown',reason='result_budget_exceeded'); return
            finish('completed',result=value)
        except asyncio.CancelledError:
            finish('cancelled_unknown'); raise
        except Exception:
            # Never persist raw exception text, args or tokens. A failure after
            # dispatch may already have modified an upstream scene.
            try: finish('failed_unknown')
            except Exception: pass # on recovery a surviving active record is marked interrupted
    async def status(self,verify,job):
        rec=await self._authorized(verify,job)
        return self._status(rec)
    def _status(self,rec):
        data={k:v for k,v in rec.items() if k in {'id','state','created','updated','progress','reason'}}
        if data['state'] in ACTIVE and rec['id'] not in self.running:
            data.update(state='interrupted_unknown',reason='terminal_state_not_persisted')
        return data
    async def list(self,verify):
        self._open()
        access=await self.sec._verify(verify)
        owner=self._owner(access.identity); result=[]; generation=self.sec._generation[access.identity]
        async def bound():
            fresh=await self.sec._verify(verify)
            if fresh.identity!=access.identity or fresh.credential_id!=access.credential_id or fresh.scopes!=access.scopes or self.sec._generation[access.identity]!=generation: raise RouteDenied('Task unavailable')
            return fresh
        for f in self._files():
            self._open()
            rec=self._read(f.stem)
            if not hmac.compare_digest(rec['owner'],owner): continue
            try: result.append(self._status(await self._authorized(bound,rec['id'])))
            except RouteDenied: continue
        # Reject identity/credential substitution during enumeration.
        await bound()
        self._open()
        return sorted(result,key=lambda x:x['created'],reverse=True)
    async def result(self,verify,job):
        rec=await self._authorized(verify,job)
        if rec['state']!='completed': raise TaskError('Complete result unavailable; inspect status')
        return rec['result']
    async def cancel(self,verify,job):
        rec=await self._authorized(verify,job)
        if rec['state']=='running':
            rec.update(state='cancel_requested',updated=time.time()); self._write(rec)
            t=self.running.get(job)
            if t: t.cancel(); await asyncio.gather(t,return_exceptions=True)
            self._open()
            rec=self._read(job)
            if rec['state']=='cancel_requested':
                rec.update(state='cancelled_unknown',updated=time.time()); self._write(rec)
        return await self.status(verify,job)
    async def remove(self,verify,job):
        rec=await self._authorized(verify,job)
        if job in self.running: raise TaskError('Task still active')
        self._file(job).unlink()
    async def close(self):
        if self.closed: return
        self.closed=True
        try:
            tasks=list(self.running.items())
            for _,t in tasks: t.cancel()
            await asyncio.gather(*(t for _,t in tasks),return_exceptions=True)
            for job,_ in tasks:
                rec=self._read(job)
                if rec['state'] in ACTIVE: rec.update(state='interrupted_unknown',updated=time.time()); self._write(rec)
        finally: self.lock.__exit__(None,None,None)
