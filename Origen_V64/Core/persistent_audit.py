"""Opt-in single-writer local audit chain. No listener or new remote tools.
Store the random 32-byte key separately from the database under host ACLs.
This detects record modification, not rollback of the entire database unless
an independently retained checkpoint is checked. A compromised key defeats it.
"""
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import time
from contextlib import asynccontextmanager
from managed_enrollment import ManagedEnrollmentSecurity
from universal_router import RouteDenied

EVENTS=frozenset('client_cancel session_delete callback_reply bridge_start bridge_finish bridge_cancel bridge_failure bridge_denied startup_paused startup_enabled paused_request global_rate_limited owner_capacity owner_rate_limited request_admitted request_closed request_denied authorization_allowed authorization_denied local_pause local_resume local_identity_revoked local_identity_enabled enrollment_pending_attempt enrollment_approval_attempt'.split())
ZERO='0'*64

class AuditError(RuntimeError): pass

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()

class AuditJournal:
    def __init__(self,path,key,*,create=False,capacity=250000,checkpoint=None):
        if type(key) is not bytes or len(key)!=32: raise ValueError('Separate 32-byte audit key required')
        if type(capacity) is not int or not 1<=capacity<=1000000: raise ValueError('Invalid capacity')
        self.key=key; self.capacity=capacity; self.broken=False
        p=Path(path).absolute()
        if not p.parent.is_dir() or p.is_symlink(): raise ValueError('Protected local directory required')
        if create:
            fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.close(fd)
        elif not p.is_file(): raise FileNotFoundError('Existing audit database required')
        self.db=sqlite3.connect(p.as_uri()+'?mode=rw',uri=True,timeout=.25)
        try:
            if create:
                with self.db:
                    self.db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY, stamp INTEGER NOT NULL, kind TEXT NOT NULL, tag TEXT NOT NULL, prev TEXT NOT NULL, mac TEXT NOT NULL)')
                    self.db.execute('CREATE TABLE meta (proof TEXT NOT NULL)')
                    self.db.execute('INSERT INTO meta VALUES (?)',(self._mac(['origen-audit-v1']),))
                    self.db.execute('PRAGMA user_version=1')
            if self.db.execute('PRAGMA user_version').fetchone()!=(1,) or self.db.execute('SELECT proof FROM meta').fetchall()!=[(self._mac(['origen-audit-v1']),)]: raise AuditError('Audit database or key mismatch')
            self.seq,self.head=self.verify(checkpoint)
        except BaseException:
            self.db.close(); raise
    def _mac(self,value): return hmac.new(self.key,canonical(value),hashlib.sha256).hexdigest()
    def principal(self,identity):
        return '' if identity is None else self._mac(['principal',identity])[:32]
    def verify(self,checkpoint=None):
        seq=0; head=ZERO; found=checkpoint is None or checkpoint==(0,ZERO)
        for n,stamp,kind,tag,prev,mac in self.db.execute('SELECT seq,stamp,kind,tag,prev,mac FROM events ORDER BY seq'):
            if n!=seq+1 or kind not in EVENTS or prev!=head or not hmac.compare_digest(mac,self._mac(['event',n,stamp,kind,tag,prev])): raise AuditError('Audit chain verification failed')
            seq,head=n,mac
            if checkpoint==(seq,head): found=True
            if seq>self.capacity: raise AuditError('Audit capacity exceeded')
        if not found: raise AuditError('Independent checkpoint missing or changed')
        return seq,head
    def append(self,kind,identity=None):
        if self.broken or kind not in EVENTS: raise AuditError('Audit unavailable')
        try:
            self.db.execute('BEGIN IMMEDIATE')
            tail=self.db.execute('SELECT seq,mac FROM events ORDER BY seq DESC LIMIT 1').fetchone() or (0,ZERO)
            if tail!=(self.seq,self.head) or self.seq>=self.capacity: raise AuditError('Audit changed or full')
            n=self.seq+1; stamp=time.time_ns(); tag=self.principal(identity); prev=self.head
            mac=self._mac(['event',n,stamp,kind,tag,prev])
            self.db.execute('INSERT INTO events VALUES (?,?,?,?,?,?)',(n,stamp,kind,tag,prev,mac)); self.db.commit()
            self.seq,self.head=n,mac
        except Exception:
            self.broken=True
            try: self.db.rollback()
            except sqlite3.Error: pass
            raise AuditError('Audit write unavailable') from None
    def checkpoint(self): return self.seq,self.head
    def close(self): self.db.close()

class AuditedManagedSecurity(ManagedEnrollmentSecurity):
    """One event-loop writer; on audit failure pause, invalidate and deny.
    Local administration must call these methods in the owning service process.
    """
    def __init__(self,*args,journal,**kwargs):
        if not isinstance(journal,AuditJournal) or journal.broken: raise ValueError('Verified audit journal required')
        self.journal=journal; self.audit_failed=False
        if kwargs.pop('start_paused',True) is not True: raise ValueError('Start paused required')
        super().__init__(*args,start_paused=True,**kwargs)
        if self.audit_failed: raise AuditError('Startup audit failed')
    def _record(self,event,identity=None):
        super()._record(event,identity)
        try: self.journal.append(event,identity if identity in self.policies else None)
        except AuditError:
            self.audit_failed=True; self._paused=True; self._epoch+=1
            for i in self.policies: self._generation[i]+=1
    @asynccontextmanager
    async def request(self,verify):
        async with super().request(verify) as handle:
            if self.audit_failed or self._paused: raise RouteDenied('Gateway unavailable')
            yield handle
    async def authorize(self,*args,**kwargs):
        allowed=await super().authorize(*args,**kwargs)
        return allowed and not self.audit_failed and not self._paused
    def resume(self):
        if self.audit_failed: raise AuditError('Audit recovery required')
        super().resume()
        if self.audit_failed: raise AuditError('Audit recovery required')
    def register_local(self,identity,*,consent_ref,expires_at):
        if self.audit_failed or identity not in self.policies: raise AuditError('Local enrollment unavailable')
        # Record the attempt before mutation; if the write fails do not grant access.
        self._record('enrollment_pending_attempt',identity)
        if self.audit_failed: raise AuditError('Local enrollment unavailable')
        self.registry.register_pending(identity,consent_ref=consent_ref,expires_at=expires_at)
    def approve_local(self,identity):
        if self.audit_failed or identity not in self.policies: raise AuditError('Local approval unavailable')
        self._record('enrollment_approval_attempt',identity)
        if self.audit_failed: raise AuditError('Local approval unavailable')
        self.registry.approve(identity)
    def revoke_identity(self,identity):
        # Revocation must remain possible even if logging has failed.
        super().revoke_identity(identity)
    def local_overview(self):
        return {'paused':self._paused,'audit_failed':self.audit_failed,'checkpoint':self.journal.checkpoint(),
                'enrollments':[{'principal_tag':self.journal.principal(i),'status':self.registry.local_status(i)} for i in self.policies]}
