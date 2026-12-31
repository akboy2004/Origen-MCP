import asyncio, tempfile, time, unittest
from pathlib import Path
from persistent_audit import AuditJournal,AuditedManagedSecurity
from managed_enrollment import EnrollmentRegistry
from local_admin import LocalAdmin
from local_security_alerts import LocalSecurityAlerts
from admin_console import AdminConsole
from gateway_security import Grant
from test_gateway_security import ISS,AUD,OWNER,OTHER,Verifier,access
from universal_router import RouteDenied
class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=Path(t.name)
        self.r=EnrollmentRegistry(p/'r',create=True);self.addCleanup(self.r.close)
        self.j=AuditJournal(p/'j',b'a'*32,create=True);self.addCleanup(self.j.close)
        self.s=AuditedManagedSecurity(ISS,AUD,{OWNER:(Grant('a','discover'),),OTHER:()},registry=self.r,journal=self.j)
        self.s.register_local(OWNER,consent_ref='receipt',expires_at=time.time()+120)
        self.allow=True;self.a=LocalAdmin(self.s);self.alert=LocalSecurityAlerts(self.s);self.c=AdminConsole(self.a,self.alert,lambda:self.allow)
        self.tag=self.j.principal(OWNER)
    async def test_approve_resume_revoke_active(self):
        self.c.approve(self.tag,'APPROVE '+self.tag);self.c.resume('RESUME')
        async with self.s.request(Verifier(access())) as h:
            self.assertTrue(await self.s.authorize(h,'a','discover'))
            self.c.revoke(self.tag,'REVOKE '+self.tag)
            self.assertFalse(await self.s.authorize(h,'a','discover'))
        self.assertEqual(self.c.snapshot()['enrollments'][0]['status']['state'],'revoked')
    async def test_gate_denies_approval_resume_but_not_revocation(self):
        self.c.approve(self.tag,'APPROVE '+self.tag);self.allow=False
        with self.assertRaises(PermissionError):self.c.resume('RESUME')
        with self.assertRaises(PermissionError):self.c.approve(self.tag,'APPROVE '+self.tag)
        self.c.revoke(self.tag,'REVOKE '+self.tag);self.assertFalse(self.r.allowed(OWNER))
    async def test_wrong_confirmation(self):
        with self.assertRaises(ValueError):self.c.approve(self.tag,'yes')
        self.assertFalse(self.r.allowed(OWNER))
        with self.assertRaises(ValueError):self.c.resume('yes')
    async def test_critical_audit_alert(self):
        self.j.broken=True
        self.assertTrue(any(x['severity']=='critical' for x in self.c.snapshot()['alerts']))
        with self.assertRaises(PermissionError):self.c.resume('RESUME')
    async def test_wrong_loop(self):
        def other():
            with self.assertRaises(RuntimeError):self.c.snapshot()
        await asyncio.to_thread(other)
    async def test_pause_invalidates(self):
        self.c.approve(self.tag,'APPROVE '+self.tag);self.c.resume('RESUME')
        async with self.s.request(Verifier(access())) as h:
            self.c.pause();self.assertFalse(await self.s.authorize(h,'a','discover'))
    async def test_no_identity_in_snapshot(self):
        import json
        s=json.dumps(self.c.snapshot());self.assertNotIn('client-a',s);self.assertNotIn('issuer.example',s)
    async def test_requires_same_boundary(self):
        from unittest.mock import Mock
        with self.assertRaises(ValueError):AdminConsole(self.a,Mock(),lambda:True)
if __name__=='__main__':unittest.main()
