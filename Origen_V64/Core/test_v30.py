import asyncio, tempfile, time, unittest
from pathlib import Path
from gateway_security import GatewaySecurity, Grant, VerifiedAccess
from recovered_mutations import MutableRecovery
from unified_host import UnifiedHost
from integrated_gateway import IntegratedGateway
from universal_router import ServerRoute,RouteDenied,RouteFailure
from protocol_extensions import VERSION,TASK_EXTENSION
from test_capability_router import RichFixture
import test_protocol_extensions as fixture

class Tests(fixture.ExtensionsTests):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.dir=Path(self.tmp.name)/'private';self.dir.mkdir(mode=0o700)
        self.rec=self.make();self.addCleanup(lambda:self.rec.close())
    def make(self):return MutableRecovery(self.g,self.dir,b'k'*32,upstream_epoch='a',durable_upstream_reviewed=True)
    async def remember(self):
        async with self.task() as scope:return await self.rec.remember(scope)
    async def mutate(self,h,action='update',responses=None,verify=None,dispatch=None):
        return await self.rec.mutate(verify or self.verify,h,protocol=VERSION,extensions={TASK_EXTENSION},dispatch=dispatch or self.dispatch,action=action,responses=responses)
    async def test_reopened_update_once(self):
        h=await self.remember();self.rec.close();self.rec=self.make()
        await self.mutate(h,responses={'ask1':{'result':{'action':'accept'}}})
        self.rec.close();self.rec=self.make()
        with self.assertRaises(RouteDenied):await self.mutate(h,responses={'ask1':{}})
        self.assertEqual(sum(m=='tasks/update' for m,_ in self.calls),1)
    async def test_uncertain_not_replayed(self):
        h=await self.remember()
        async def fail(s,m,p):
            if m=='tasks/update':self.calls.append((m,p));raise OSError('connection lost')
            return await self.dispatch(s,m,p)
        with self.assertRaises(OSError):await self.mutate(h,responses={'ask1':{}},dispatch=fail)
        self.rec.close();self.rec=self.make()
        with self.assertRaises(RouteDenied):await self.mutate(h,responses={'ask1':{}})
        self.assertEqual(sum(m=='tasks/update' for m,_ in self.calls),1)
        self.assertIn('attempted_unknown',self.rec._read(h)['mutations'].values())
    async def test_cancel_once(self):
        h=await self.remember();await self.mutate(h,'cancel')
        with self.assertRaises(RouteDenied):await self.mutate(h,'cancel')
        with self.assertRaises(RouteDenied):await self.mutate(h,responses={'ask1':{}})
        self.assertEqual(sum(m=='tasks/cancel' for m,_ in self.calls),1)
    async def test_unrequested_input(self):
        h=await self.remember()
        with self.assertRaises(RouteDenied):await self.mutate(h,responses={'other':{}})
        self.assertNotIn('mutations',self.rec._read(h))
    async def test_terminal(self):
        h=await self.remember();self.result['status']='completed'
        with self.assertRaises(RouteDenied):await self.mutate(h,'cancel')
    async def test_revoked(self):
        h=await self.remember();self.sec.revoke_identity(self.ident)
        with self.assertRaises(RouteDenied):await self.mutate(h,'cancel')
        self.assertEqual(self.opened,1)
    async def test_concurrent_duplicate(self):
        h=await self.remember()
        result=await asyncio.gather(*(self.mutate(h,responses={'ask1':{}}) for _ in range(2)),return_exceptions=True)
        self.assertEqual(sum(isinstance(x,RouteDenied) for x in result),1)
        self.assertEqual(sum(m=='tasks/update' for m,_ in self.calls),1)
    async def test_wrong_task(self):
        h=await self.remember();self.result['taskId']='other'
        with self.assertRaises(RouteFailure):await self.mutate(h,'cancel')
    async def test_foreign(self):
        h=await self.remember();other=('issuer','other','client')
        self.g.security=GatewaySecurity('issuer','aud',{other:(Grant('a','connect'),Grant('a','call',all_keys=True))})
        async def verify():return VerifiedAccess(*other,frozenset({'aud'}),frozenset(),time.time()+100,'foreign')
        with self.assertRaises(RouteDenied):await self.mutate(h,'cancel',verify=verify)
        self.assertEqual(self.opened,1)
    async def test_unified_task_and_native(self):
        f=RichFixture();o=IntegratedGateway(self.sec,[ServerRoute('a',f.connect,allow_all_tools=True)],{},{});u=UnifiedHost(o,extensions={'a':self.g},recovery={'a':self.rec})
        self.addAsyncCleanup(u.close)
        kw=dict(protocol=VERSION,extensions={TASK_EXTENSION},dispatch=self.dispatch)
        initial,h=await u.start_task(self.verify,'a','render',{},**kw)
        self.assertIs(initial,self.initial);self.assertIs(await u.poll(self.verify,'a',h,**kw),self.result)
        await u.mutate(self.verify,'a',h,action='cancel',**kw)
        self.initial={'content':[{'type':'text','text':'native'}]}
        result,handle=await u.start_task(self.verify,'a','render',{},**kw)
        self.assertIs(result,self.initial);self.assertIsNone(handle)
        self.assertIs(await u.dispatch(self.verify,'tools/call',{'server_id':'a','name':'look'}),f.result)
    async def test_unified_no_registry(self):
        f=RichFixture();o=IntegratedGateway(self.sec,[ServerRoute('a',f.connect,allow_all_tools=True)],{},{});u=UnifiedHost(o,extensions={'a':self.g});self.addAsyncCleanup(u.close)
        with self.assertRaises(RouteDenied):await u.start_task(self.verify,'a','render',{},protocol=VERSION,extensions={TASK_EXTENSION},dispatch=self.dispatch)
        self.assertEqual(self.opened,0)
    async def test_unified_mismatched_security(self):
        f=RichFixture();o=IntegratedGateway(GatewaySecurity('issuer','aud',{}),[ServerRoute('a',f.connect,allow_all_tools=True)],{},{});self.addAsyncCleanup(o.close)
        with self.assertRaises(ValueError):UnifiedHost(o,extensions={'a':self.g})
