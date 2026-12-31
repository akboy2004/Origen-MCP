import tempfile
import time
import unittest
import sqlite3
from pathlib import Path
from managed_enrollment import EnrollmentRegistry, ManagedEnrollmentSecurity
from gateway_security import Grant, LegacySessionBindings
from universal_router import RouteDenied
from test_gateway_security import ISS,AUD,OWNER,OTHER,Verifier,access

class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'registry.db'
        self.r=EnrollmentRegistry(self.path,create=True);self.addCleanup(self.r.close)
    def security(self,r=None):
        return ManagedEnrollmentSecurity(ISS,AUD,{OWNER:(Grant('a','discover'),),OTHER:(Grant('a','discover'),)},registry=r or self.r,start_paused=False)
    def enroll(self,identity=OWNER):
        self.r.register_pending(identity,consent_ref='receipt-1',expires_at=time.time()+600)
        self.r.approve(identity)
    async def test_default_deny_pending_then_approved(self):
        s=self.security();v=Verifier(access())
        for i in range(2):
            with self.assertRaises(RouteDenied):
                async with s.request(v): pass
            if i==0:self.r.register_pending(OWNER,consent_ref='receipt-1',expires_at=time.time()+600)
        self.r.approve(OWNER)
        async with s.request(v) as h:self.assertTrue(await s.authorize(h,'a','discover'))
    async def test_revoke_active_and_restart(self):
        self.enroll(); self.enroll(OTHER); s=self.security();v=Verifier(access()); b=LegacySessionBindings(s)
        async with s.request(v) as h:
            await b.bind(h,'session-1');s.revoke_identity(OWNER)
            self.assertFalse(await s.authorize(h,'a','discover'))
            self.assertFalse(await b.check(h,'session-1'))
        r=EnrollmentRegistry(self.path);self.addCleanup(r.close); s2=self.security(r)
        with self.assertRaises(RouteDenied):
            async with s2.request(Verifier(access(credential_id='rotated'))):pass
        async with s2.request(Verifier(access(OTHER))) as h:self.assertTrue(await s2.authorize(h,'a','discover'))
        with self.assertRaises(ValueError):s2.enable_identity(OWNER)
    async def test_other_connection_revocation(self):
        self.enroll();s=self.security();r=EnrollmentRegistry(self.path);self.addCleanup(r.close)
        async with s.request(Verifier(access())) as h:
            r.revoke(OWNER)
            self.assertFalse(await s.authorize(h,'a','discover'))
    async def test_registry_failure_denies(self):
        self.enroll();s=self.security();r=EnrollmentRegistry(self.path);s2=self.security(r);r.close()
        with self.assertRaises(RouteDenied):
            async with s2.request(Verifier(access())):pass
        async with s.request(Verifier(access())) as h:self.assertTrue(await s.authorize(h,'a','discover'))
    async def test_grants_still_required(self):
        self.enroll();s=self.security()
        async with s.request(Verifier(access())) as h:self.assertFalse(await s.authorize(h,'a','call','anything'))
    def test_revoked_cannot_reenroll(self):
        self.r.revoke(OWNER)
        with self.assertRaises(sqlite3.IntegrityError):self.enroll()
        with self.assertRaises(ValueError):self.r.approve(OWNER)
    def test_expiry(self):
        self.enroll();self.r._db.execute('UPDATE enrollment SET expires=0');self.r._db.commit()
        self.assertFalse(self.r.allowed(OWNER))
    def test_invalid_consent(self):
        with self.assertRaises(ValueError):self.r.register_pending(OWNER,consent_ref='secret token',expires_at=time.time()+100)
    def test_no_recreate_or_overwrite(self):
        with self.assertRaises(FileExistsError):EnrollmentRegistry(self.path,create=True)
        with self.assertRaises(FileNotFoundError):EnrollmentRegistry(self.path.with_name('missing.db'))
        self.assertFalse(self.path.with_name('missing.db').exists())
