import asyncio, json, sys, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import asynccontextmanager
from protocol_extensions import ExtensionGateway, VERSION, TASK_EXTENSION
from gateway_security import GatewaySecurity, Grant, VerifiedAccess
from mcp_manager import approve,preview
from universal_router import RouteDenied,RouteFailure

class ExtensionsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name); self.cfg=root/'config.json'; pol=root/'policy.json'; self.state=root/'state'
        self.cfg.write_text(json.dumps({'mcpServers':{'a':{'command':sys.executable}}}))
        pol.write_text(json.dumps({'servers':{'a':{'tools':['render'],'resources':['scene://a']}}}))
        approve(self.cfg,pol,self.state,preview(self.cfg).digest)
        self.ident=('issuer','owner','client'); self.live=True
        self.sec=GatewaySecurity('issuer','aud',{self.ident:(Grant('a','connect'),Grant('a','call',all_keys=True),Grant('a','read_resource',all_keys=True))})
        self.opened=0; self.closed=0; self.calls=[]; self.events=[{'uri':'scene://private'}, {'uri':'scene://a','meta':{'x':'native'}}]; self.honored=['scene://a']
        self.initial={'resultType':'task','taskId':'server-task','status':'working'}
        self.result={'resultType':'complete','taskId':'server-task','status':'input_required','inputRequests':{'ask1':{'method':'elicitation/create'}}}
        @asynccontextmanager
        async def connector(_):
            self.opened+=1
            try: yield self
            finally:self.closed+=1
        self.g=ExtensionGateway(self.sec,self.cfg,self.state,only='a',connector=connector)
    async def verify(self):
        return VerifiedAccess(*self.ident,frozenset({'aud'}),frozenset(),time.time()+100 if self.live else 0,'credential')
    async def list_tools(self):return {'tools':[{'name':'render'}]}
    @asynccontextmanager
    async def listen(self,**kwargs):
        self.calls.append(('listen',kwargs)); outer=self
        class Stream:
            honored=SimpleNamespace(resource_subscriptions=outer.honored)
            async def __aiter__(self):
                for e in outer.events:yield e
        yield Stream()
    async def dispatch(self,s,method,params):
        self.assertIs(s,self); self.calls.append((method,params))
        if method=='tools/call':return self.initial
        if method=='tasks/get':return self.result
        return {}
    def task(self,**kw):return self.g.tool_task(self.verify,'render',{'size':4096},protocol=VERSION,extensions={TASK_EXTENSION},dispatch=self.dispatch,**kw)
    async def test_native_task_lifecycle(self):
        async with self.task() as t:
            self.assertIs(t.initial,self.initial); self.assertIs(await t.get(),self.result)
            await t.update({'ask1':{'result':{'action':'accept'}}}); await t.cancel()
            self.result={'resultType':'complete','taskId':'server-task','status':'completed','result':{'content':[{'type':'image','data':'AAAA','mimeType':'image/png'}],'structuredContent':{'name':'original'}}}
            self.assertIs(await t.get(),self.result)
            with self.assertRaises(RouteDenied):await t.cancel()
        self.assertEqual(self.opened,self.closed);self.assertEqual(self.calls[1][1]['taskId'],'server-task')
    async def test_immediate_result_unchanged(self):
        self.initial={'content':[{'type':'text','text':'unchanged'}]}
        async with self.task() as t:
            self.assertIs(t.initial,self.initial)
            with self.assertRaises(RouteDenied):await t.get()
    async def test_unknown_input_and_duplicate(self):
        async with self.task() as t:
            await t.get()
            with self.assertRaises(RouteDenied):await t.update({'private':{}})
            await t.update({'ask1':{}}); await t.get()
            with self.assertRaises(RouteDenied):await t.update({'ask1':{}})
        self.assertEqual(sum(m=='tasks/update' for m,_ in self.calls),1)
    async def test_cross_task_and_expired_scope(self):
        async with self.task() as t:
            with self.assertRaises(RouteDenied):await asyncio.create_task(t.get())
        with self.assertRaises(RouteDenied):await t.get()
    async def test_wrong_task_id(self):
        self.result['taskId']='other'
        async with self.task() as t:
            with self.assertRaises(RouteFailure):await t.get()
    async def test_revocation(self):
        async with self.task() as t:
            self.sec.revoke_identity(self.ident)
            with self.assertRaises(RouteDenied):await t.get()
        self.assertEqual(len(self.calls),1)
    async def test_no_extension_no_call(self):
        with self.assertRaises(RouteDenied):
            async with self.g.tool_task(self.verify,'render',{},protocol='2025-11-25',extensions=set(),dispatch=self.dispatch):pass
        self.assertEqual(self.opened,0)
    async def test_subscription_exact_native(self):
        seen=[]
        async def deliver(e):seen.append(e)
        await self.g.watch_resource(self.verify,'scene://a',protocol=VERSION,deliver=deliver,event_uri=lambda e:e['uri'])
        self.assertEqual(len(seen),1); self.assertIs(seen[0],self.events[1]); self.assertEqual(self.closed,1)
    async def test_subscription_denied_before_connection(self):
        async def deliver(e):self.fail('unexpected')
        with self.assertRaises(RouteDenied):await self.g.watch_resource(self.verify,'scene://private',protocol=VERSION,deliver=deliver,event_uri=lambda e:e['uri'])
        self.assertEqual(self.opened,0)
    async def test_subscription_not_honored(self):
        self.honored=[]
        async def deliver(e):self.fail('unexpected')
        with self.assertRaises(RouteFailure):await self.g.watch_resource(self.verify,'scene://a',protocol=VERSION,deliver=deliver,event_uri=lambda e:e['uri'])
    async def test_subscription_revocation(self):
        self.events=[self.events[1],self.events[1]]; seen=[]
        async def deliver(e):seen.append(e);self.sec.revoke_identity(self.ident)
        with self.assertRaises(RouteDenied):await self.g.watch_resource(self.verify,'scene://a',protocol=VERSION,deliver=deliver,event_uri=lambda e:e['uri'])
        self.assertEqual(len(seen),1);self.assertEqual(self.closed,1)
    async def test_config_change(self):
        self.cfg.write_text(self.cfg.read_text()+' ')
        with self.assertRaises(RouteDenied):
            async with self.task():pass
        self.assertEqual(self.opened,0)
    async def test_unauthorized(self):
        self.live=False
        with self.assertRaises(RouteDenied):
            async with self.task():pass
        self.assertEqual(self.opened,0)
    async def test_uncertain_call_not_retried(self):
        async def fail(*a):self.calls.append('attempt');raise RuntimeError('uncertain')
        self.dispatch=fail
        with self.assertRaises(RuntimeError):
            async with self.task():pass
        self.assertEqual(self.calls,['attempt']);self.assertEqual(self.closed,1)
