import tempfile,time,unittest,sqlite3
from pathlib import Path
from persistent_audit import AuditJournal,AuditError,AuditedManagedSecurity
from managed_enrollment import EnrollmentRegistry
from gateway_security import Grant
from test_gateway_security import ISS,AUD,OWNER,OTHER,Verifier,access
from universal_router import RouteDenied

class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)
        self.key=b'x'*32
        self.j=AuditJournal(self.p/'audit.db',self.key,create=True);self.addCleanup(self.j.close)
        self.r=EnrollmentRegistry(self.p/'registry.db',create=True);self.addCleanup(self.r.close)
    def security(self):
        return AuditedManagedSecurity(ISS,AUD,{OWNER:(Grant('a','discover'),),OTHER:(Grant('a','discover'),)},registry=self.r,journal=self.j)
    def enroll(self,s,identity=OWNER):
        s.register_local(identity,consent_ref='receipt-1',expires_at=time.time()+600);s.approve_local(identity)
    def test_reopen_and_checkpoint(self):
        self.j.append('local_pause',OWNER); c=self.j.checkpoint();self.j.append('local_resume')
        j=AuditJournal(self.p/'audit.db',self.key,checkpoint=c);self.addCleanup(j.close)
        self.assertEqual(j.checkpoint(),self.j.checkpoint())
    def test_wrong_key_even_empty(self):
        with self.assertRaises(AuditError):AuditJournal(self.p/'audit.db',b'y'*32)
    def test_tampering(self):
        self.j.append('local_pause');self.j.db.execute("UPDATE events SET kind='local_resume'");self.j.db.commit()
        with self.assertRaises(AuditError):self.j.verify()
    def test_tail_deletion_checkpoint(self):
        self.j.append('local_pause');c=self.j.checkpoint();self.j.db.execute('DELETE FROM events');self.j.db.commit()
        with self.assertRaises(AuditError):AuditJournal(self.p/'audit.db',self.key,checkpoint=c)
        with self.assertRaises(AuditError):self.j.append('local_resume')
    def test_no_raw_identity(self):
        self.j.append('local_pause',OWNER);r=self.j.db.execute('SELECT tag FROM events').fetchone()[0]
        self.assertEqual(len(r),32);self.assertEqual(r,self.j.principal(OWNER));self.assertNotEqual(r,self.j.principal(OTHER))
    async def test_managed_flow(self):
        s=self.security();self.enroll(s);s.resume()
        async with s.request(Verifier(access())) as h:
            self.assertTrue(await s.authorize(h,'a','discover'));s.revoke_identity(OWNER)
            self.assertFalse(await s.authorize(h,'a','discover'))
        self.assertEqual(s.local_overview()['enrollments'][0]['status']['state'],'revoked')
        self.assertEqual(self.j.verify(),self.j.checkpoint())
    async def test_write_failure_blocks_admission(self):
        s=self.security();self.enroll(s);s.resume();self.j.capacity=self.j.seq
        with self.assertRaises(RouteDenied):
            async with s.request(Verifier(access())):self.fail('admitted')
        self.assertTrue(s.audit_failed)
        with self.assertRaises(AuditError):s.resume()
        s.revoke_identity(OWNER);self.assertFalse(self.r.allowed(OWNER))
    async def test_write_failure_blocks_authorization(self):
        s=self.security();self.enroll(s);s.resume()
        async with s.request(Verifier(access())) as h:
            self.j.capacity=self.j.seq
            self.assertFalse(await s.authorize(h,'a','discover'))
    def test_no_approval_on_audit_failure(self):
        s=self.security();s.register_local(OWNER,consent_ref='receipt-1',expires_at=time.time()+600);self.j.capacity=self.j.seq
        with self.assertRaises(AuditError):s.approve_local(OWNER)
        self.assertFalse(self.r.allowed(OWNER))
    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):AuditJournal(self.p/'audit.db',self.key,create=True)
    def test_second_writer_detected(self):
        j=AuditJournal(self.p/'audit.db',self.key);self.addCleanup(j.close);j.append('local_pause')
        with self.assertRaises(AuditError):self.j.append('local_resume')

    def test_local_admin_requires_exact_confirmation(self):
        from local_admin import LocalAdmin
        s=self.security();s.register_local(OWNER,consent_ref='receipt-1',expires_at=time.time()+600)
        a=LocalAdmin(s);tag=self.j.principal(OWNER)
        with self.assertRaises(ValueError):a.approve(tag,confirm='yes')
        self.assertFalse(self.r.allowed(OWNER));a.approve(tag,confirm='APPROVE '+tag)
        self.assertTrue(self.r.allowed(OWNER))
        with self.assertRaises(ValueError):a.revoke(tag,confirm='REVOKE '+self.j.principal(OTHER))
        a.revoke(tag,confirm='REVOKE '+tag);self.assertFalse(self.r.allowed(OWNER))
    def test_local_admin_pause_and_resume(self):
        from local_admin import LocalAdmin
        s=self.security();a=LocalAdmin(s)
        with self.assertRaises(ValueError):a.resume(confirm='yes')
        a.resume(confirm='RESUME');self.assertFalse(a.overview()['paused']);a.pause();self.assertTrue(a.overview()['paused'])
