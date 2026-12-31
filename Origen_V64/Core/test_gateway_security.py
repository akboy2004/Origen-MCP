import asyncio
import time
import unittest
from contextlib import asynccontextmanager
from dataclasses import replace
from gateway_security import GatewaySecurity, VerifiedAccess, Grant, LegacySessionBindings
from universal_router import UniversalRouter, ServerRoute, RouteDenied

ISS='https://issuer.example'; AUD='https://gateway.example/mcp'
OWNER=(ISS,'owner','client-a'); OTHER=(ISS,'other','client-b')
def access(who=OWNER, **kw):
    data=dict(issuer=who[0],subject=who[1],client_id=who[2],audiences=frozenset({AUD}),scopes=frozenset({'read','write'}),expires_at=time.time()+600,credential_id='credential-1')
    data.update(kw); return VerifiedAccess(**data)
class Verifier:
    def __init__(self,a): self.current=a; self.calls=0
    async def __call__(self): self.calls+=1; return self.current

def security(**kw):
    return GatewaySecurity(ISS,AUD,{OWNER:(Grant('blender','discover'),Grant('blender','call',all_keys=True,required_scopes=frozenset({'write'})),Grant('blender','connect'),Grant('blender','read_resource',keys=frozenset({'scene://current'}))),OTHER:(Grant('unity','discover'),)},**kw)

class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_authorized_full_tool_names(self):
        s=security(); v=Verifier(access())
        async with s.request(v) as h:
            self.assertTrue(await s.authorize(h,'blender','call','new-tool'))
            self.assertTrue(await s.authorize(h,'blender','discover'))
            self.assertFalse(await s.authorize(h,'unity','call','new-tool'))
            self.assertGreaterEqual(v.calls,4)
    async def test_resource_exact(self):
        s=security()
        async with s.request(Verifier(access())) as h:
            self.assertTrue(await s.authorize(h,'blender','read_resource','scene://current'))
            self.assertFalse(await s.authorize(h,'blender','read_resource','scene://other'))
    async def test_untrusted_dict(self):
        self.assertFalse(await security().authorize({'subject':'owner'},'blender','call','x'))
    async def test_wrong_audience(self):
        with self.assertRaises(RouteDenied):
            async with security().request(Verifier(access(audiences=frozenset({'other'})))): pass
    async def test_wrong_issuer(self):
        with self.assertRaises(RouteDenied):
            async with security().request(Verifier(access(issuer='https://wrong.example'))): pass
    async def test_wrong_client(self):
        with self.assertRaises(RouteDenied):
            async with security().request(Verifier(access(client_id='client-b'))): pass
    async def test_expired(self):
        with self.assertRaises(RouteDenied):
            async with security().request(Verifier(access(expires_at=time.time()-1))): pass
    async def test_revoked_provider(self):
        s=security(); v=Verifier(access())
        async with s.request(v) as h:
            v.current=None
            self.assertFalse(await s.authorize(h,'blender','call','x'))
    async def test_expiry_mid_request(self):
        s=security(); v=Verifier(access())
        async with s.request(v) as h:
            v.current=replace(v.current,expires_at=time.time()-1)
            self.assertFalse(await s.authorize(h,'blender','call','x'))
    async def test_credential_swap(self):
        s=security(); v=Verifier(access())
        async with s.request(v) as h:
            v.current=replace(v.current,credential_id='credential-2')
            self.assertFalse(await s.authorize(h,'blender','call','x'))
    async def test_identity_swap(self):
        s=security(); v=Verifier(access())
        async with s.request(v) as h:
            v.current=access(OTHER)
            self.assertFalse(await s.authorize(h,'unity','discover'))
    async def test_scope_reduction(self):
        s=security(); v=Verifier(access())
        async with s.request(v) as h:
            v.current=replace(v.current,scopes=frozenset({'read'}))
            self.assertFalse(await s.authorize(h,'blender','call','x'))
            self.assertTrue(await s.authorize(h,'blender','discover'))
    async def test_scope_escalation_denied(self):
        s=security(); v=Verifier(access(scopes=frozenset({'read'})))
        async with s.request(v) as h:
            v.current=replace(v.current,scopes=frozenset({'read','write'}))
            self.assertFalse(await s.authorize(h,'blender','call','x'))
    async def test_local_emergency_revoke_and_resume(self):
        s=security(); v=Verifier(access())
        async with s.request(v) as h:
            s.revoke_identity(OWNER)
            self.assertFalse(await s.authorize(h,'blender','call','x'))
            with self.assertRaises(RouteDenied):
                async with s.request(v): pass
            s.enable_identity(OWNER)
            self.assertFalse(await s.authorize(h,'blender','call','x'))
            async with s.request(v) as h2: self.assertTrue(await s.authorize(h2,'blender','call','x'))
    async def test_closed_handle(self):
        s=security()
        async with s.request(Verifier(access())) as h: pass
        self.assertFalse(await s.authorize(h,'blender','discover'))
    async def test_different_security_instance(self):
        s=security(); s2=security()
        async with s.request(Verifier(access())) as h:
            self.assertFalse(await s2.authorize(h,'blender','discover'))
    async def test_capacity(self):
        s=security(max_active=1); v=Verifier(access())
        async with s.request(v):
            with self.assertRaises(RouteDenied):
                async with s.request(v): pass
        async with s.request(v): pass
    async def test_verifier_timeout(self):
        s=security(verify_timeout=.01)
        async def slow(): await asyncio.sleep(1); return access()
        with self.assertRaises(RouteDenied):
            async with s.request(slow): pass
        self.assertEqual(s._opening,0)
    async def test_verifier_exception_safe(self):
        async def broken(): raise RuntimeError('secret error')
        with self.assertRaisesRegex(RouteDenied,'^Authorization required$'):
            async with security().request(broken): pass
    async def test_request_cleanup_cancel(self):
        s=security(); entered=asyncio.Event()
        async def job():
            async with s.request(Verifier(access())): entered.set(); await asyncio.sleep(10)
        t=asyncio.create_task(job()); await entered.wait(); t.cancel()
        with self.assertRaises(asyncio.CancelledError): await t
        self.assertFalse(s._active)
    async def test_legacy_cross_user_and_refresh(self):
        s=security(); b=LegacySessionBindings(s)
        async with s.request(Verifier(access())) as h: await b.bind(h,'generated-session')
        async with s.request(Verifier(access(OTHER))) as h:
            self.assertFalse(await b.check(h,'generated-session'))
            self.assertFalse(await b.close(h,'generated-session'))
        async with s.request(Verifier(access(credential_id='refreshed'))) as h:
            self.assertTrue(await b.check(h,'generated-session'))
            self.assertTrue(await b.close(h,'generated-session'))
            self.assertFalse(await b.check(h,'generated-session'))
    async def test_legacy_revoked_generation(self):
        s=security(); b=LegacySessionBindings(s)
        async with s.request(Verifier(access())) as h: await b.bind(h,'session')
        s.revoke_identity(OWNER); s.enable_identity(OWNER)
        async with s.request(Verifier(access())) as h: self.assertFalse(await b.check(h,'session'))
    async def test_legacy_duplicate_and_capacity(self):
        s=security(); b=LegacySessionBindings(s,capacity=1)
        async with s.request(Verifier(access())) as h:
            await b.bind(h,'session')
            for sid in ['session','second']:
                with self.assertRaises(RouteDenied): await b.bind(h,sid)
    async def test_router_native_output_and_no_credential_forward(self):
        s=security(); native={'content':[{'type':'image','data':'YWJj','mimeType':'image/png'},{'type':'text','text':'exact'}],'structuredContent':{'value':1},'isError':False}
        class Session:
            async def list_tools(self): return {'tools':[{'name':'new-tool','inputSchema':{'type':'object'}}]}
            async def call_tool(self,name,**kw):
                self.args=kw; return native
        session=Session()
        @asynccontextmanager
        async def connect(): yield session
        r=UniversalRouter([ServerRoute('blender',connect,allow_all_tools=True)],s.authorize)
        async with s.request(Verifier(access())) as h:
            self.assertIs(await r.call_tool(h,'blender','new-tool',{'n':1}),native)
            self.assertEqual(session.args,{'arguments':{'n':1}})
    async def test_router_denies_revoked_before_execute(self):
        s=security(); v=Verifier(access()); called=[]
        class Session:
            async def list_tools(self):
                v.current=None; return {'tools':[{'name':'x'}]}
            async def call_tool(self,*a,**kw): called.append(True)
        @asynccontextmanager
        async def connect(): yield Session()
        r=UniversalRouter([ServerRoute('blender',connect,allow_all_tools=True)],s.authorize)
        async with s.request(v) as h:
            with self.assertRaises(RouteDenied): await r.call_tool(h,'blender','x')
        self.assertFalse(called)
