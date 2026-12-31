"""Local central Origen authorization registry. No remote admin API or device agent.
Keys are verified issuer/subject/client triples, not hardware identities. A real
provider must issue distinct identities for independently revocable installations.
Use a protected owner-only local database; no network shares or untrusted writers.
"""
import json
import math
import os
from pathlib import Path
import sqlite3
import time
from defense_gateway import DefenseGatewaySecurity
from gateway_security import VerifiedAccess


def _key(identity):
    if not isinstance(identity, tuple) or len(identity)!=3 or any(
        not isinstance(v,str) or not 0<len(v)<=8192 or any(ord(c)<32 or ord(c)==127 for c in v)
        for v in identity):
        raise ValueError('Verified identity triple required')
    return json.dumps(identity,ensure_ascii=True,separators=(',',':'))


class EnrollmentRegistry:
    """Explicit local create/open. No implicit recreation on loss or corruption.
    Pending registrations never grant access. Revocation is terminal for an identity.
    Consent must be obtained independently by the operator; the receipt is a local
    record, NOT cryptographic evidence of consent or a device attestation.
    """
    def __init__(self,path,*,create=False):
        p=Path(path).absolute()
        if not p.parent.is_dir() or p.is_symlink():
            raise ValueError('Use an existing protected local directory')
        if create:
            fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            os.close(fd)
        elif not p.is_file():
            raise FileNotFoundError('Existing enrollment registry required')
        self._db=sqlite3.connect(p.as_uri()+'?mode=rw',uri=True,timeout=0.25)
        try:
            if create:
                with self._db:
                    self._db.execute('''CREATE TABLE enrollment (
                        identity TEXT PRIMARY KEY, state TEXT NOT NULL CHECK(state IN ('pending','approved','revoked')),
                        consent_ref TEXT NOT NULL, expires REAL NOT NULL,
                        changed REAL NOT NULL)''')
                    self._db.execute('PRAGMA user_version=1')
            if self._db.execute('PRAGMA user_version').fetchone()!=(1,):
                raise ValueError('Unknown enrollment registry version')
            self._db.execute('SELECT identity,state,consent_ref,expires,changed FROM enrollment LIMIT 0')
        except BaseException:
            self._db.close()
            raise
    def register_pending(self,identity,*,consent_ref,expires_at):
        """Trusted operator only; record independently confirmed voluntary consent.
        Never put secrets or personal content in consent_ref; use a local receipt ID.
        """
        if not isinstance(consent_ref,str) or not 1<=len(consent_ref)<=128 or any(
            not(c.isascii() and (c.isalnum() or c in '-_.')) for c in consent_ref):
            raise ValueError('Use a nonsecret consent receipt ID')
        if type(expires_at) not in (float,int) or not math.isfinite(expires_at) or expires_at<=time.time():
            raise ValueError('Future enrollment expiry required')
        with self._db:
            self._db.execute('INSERT INTO enrollment VALUES (?,?,?,?,?)',
                (_key(identity),'pending',consent_ref,expires_at,time.time()))
    def approve(self,identity):
        with self._db:
            cur=self._db.execute("UPDATE enrollment SET state='approved',changed=? WHERE identity=? AND state='pending' AND expires>?",
                (time.time(),_key(identity),time.time()))
            if cur.rowcount!=1: raise ValueError('Unexpired pending enrollment required')
    def revoke(self,identity):
        # Durable terminal denial, including identities that have never enrolled.
        with self._db:
            self._db.execute("INSERT INTO enrollment VALUES (?,'revoked','none',0,?) ON CONFLICT(identity) DO UPDATE SET state='revoked',changed=excluded.changed",
                (_key(identity),time.time()))
    def allowed(self,identity):
        try:
            row=self._db.execute('SELECT state,expires FROM enrollment WHERE identity=?',(_key(identity),)).fetchone()
            return bool(row and row[0]=='approved' and row[1]>time.time())
        except (sqlite3.Error,ValueError,TypeError,OverflowError):
            return False
    def local_status(self,identity):
        row=self._db.execute('SELECT state,expires,changed FROM enrollment WHERE identity=?',(_key(identity),)).fetchone()
        return None if row is None else dict(zip(('state','expires_at','changed_at'),row))
    def close(self): self._db.close()


class ManagedEnrollmentSecurity(DefenseGatewaySecurity):
    """Require both current registry approval and existing verified identity/grants.
    Supply the SAME instance to all managed routes. Do not expose registry methods
    as MCP tools. No changes to a participant's independent local software.
    """
    def __init__(self,issuer,audience,policies,*,registry,**kwargs):
        if not isinstance(registry,EnrollmentRegistry): raise ValueError('Reviewed registry required')
        self.registry=registry
        super().__init__(issuer,audience,policies,**kwargs)
    def _valid(self,access):
        return (isinstance(access,VerifiedAccess) and super()._valid(access)
                and self.registry.allowed(access.identity))
    def revoke_identity(self,identity):
        if identity not in self.policies: raise ValueError('Unknown local identity')
        self.registry.revoke(identity)
        super().revoke_identity(identity)
    def enable_identity(self,identity):
        if not self.registry.allowed(identity): raise ValueError('Enrollment not approved')
        super().enable_identity(identity)
