import asyncio, unittest, httpx
from local_session_registry import LocalSessions
from loopback_mcp_http import LoopbackMCP, PROTOCOL
from test_assured_gateway import Tests as Fixture
from universal_router import RouteBusy, RouteDenied

class RegistryTests(unittest.TestCase):
    def test_capacity_expiry_and_binding(self):
        t=[0]; r=LocalSessions(capacity=2,per_identity=1,lifetime=1,clock=lambda:t[0]); a=(('i','a','c'),'cred',frozenset(),0,0); b=(('i','b','c'),'cred',frozenset(),0,0)
        s=r.create(a);r.create(b)
        with self.assertRaises(RouteBusy):r.create(a)
        with self.assertRaises(RouteDenied):r.get(s.key,b)
        t[0]=1
        with self.assertRaises(RouteDenied):r.get(s.key,a)
        self.assertNotEqual(r.create(a).key,s.key)
    def test_id_bound_and_release(self):
        r=LocalSessions(); b=(('i','a','c'),'cred',frozenset(),0,0);s=r.create(b)
        with self.assertRaises(RouteDenied):r.reserve(s,b,1)
        s.ready=True;r.reserve(s,b,1)
        with self.assertRaises(RouteBusy):r.reserve(s,b,1)
        r.release(s,1);r.reserve(s,b,1);r.close(s,b)
        with self.assertRaises(RouteDenied):r.check(s,b)
    def test_limits(self):
        for kw in ({'capacity':0},{'per_identity':65},{'lifetime':0},{'lifetime':True}):
            with self.assertRaises(ValueError):LocalSessions(**kw)

class SessionWireTests(Fixture):
    async def asyncSetUp(self):
        await super().asyncSetUp(); self.t=[0];self.sessions=LocalSessions(clock=lambda:self.t[0],lifetime=10)
        self.app=LoopbackMCP(self.host,server_id='a',sessions=self.sessions)
        self.c=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='http://127.0.0.1:8768',headers={'Authorization':'Bearer '+self.token(),'Accept':'application/json, text/event-stream','MCP-Protocol-Version':PROTOCOL});self.addAsyncCleanup(self.c.aclose)
    async def call_wire(self,key=None,*,rid=1,method='tools/call',params=None,headers=None):
        h=dict(headers or {});p={'jsonrpc':'2.0','method':method,'params':{'name':'look'} if params is None else params}
        if rid is not None:p['id']=rid
        if key is not None:h['Mcp-Session-Id']=key
        return await self.c.post('/mcp',json=p,headers=h)
    async def init(self):
        r=await self.call_wire(method='initialize',params={'protocolVersion':PROTOCOL,'capabilities':{},'clientInfo':{'name':'test','version':'1'}});self.assertEqual(r.status_code,200);return r.headers['mcp-session-id']
    async def ready(self,key):
        r=await self.call_wire(key,method='notifications/initialized',params={},rid=None);self.assertEqual(r.status_code,202)
    async def delete(self,key):return await self.c.delete('/mcp',headers={'Mcp-Session-Id':key})
    async def test_session_lifecycle_native(self):
        self.assertEqual((await self.call_wire()).status_code,400)
        k=await self.init();self.assertEqual((await self.call_wire(k)).status_code,403);self.assertEqual(self.f.opened,0)
        await self.ready(k);r=await self.call_wire(k);self.assertEqual(r.json()['result'],self.f.result)
        self.assertEqual((await self.delete(k)).status_code,204);self.assertEqual((await self.call_wire(k)).status_code,404)
    async def test_session_unknown_and_missing_auth(self):
        k=await self.init();await self.ready(k)
        self.assertEqual((await self.call_wire('A'*43)).status_code,404)
        self.assertEqual((await self.call_wire(k,headers={'Authorization':''})).status_code,401)
        self.assertEqual(self.f.opened,0)
    async def test_session_other_credential(self):
        k=await self.init();await self.ready(k)
        r=await self.call_wire(k,headers={'Authorization':'Bearer '+self.token(jti='other')});self.assertEqual(r.status_code,404);self.assertEqual(self.f.opened,0)
    async def test_session_expired(self):
        k=await self.init();await self.ready(k);self.t[0]=10
        self.assertEqual((await self.call_wire(k)).status_code,404);self.assertEqual(self.f.opened,0)
    async def test_session_pause_resume_invalidates(self):
        k=await self.init();await self.ready(k);self.s.pause();self.s.resume()
        self.assertEqual((await self.call_wire(k)).status_code,404);self.assertEqual(self.f.opened,0)
    async def test_session_revoke(self):
        k=await self.init();await self.ready(k);self.s.revoke_identity(next(iter(self.grants)))
        self.assertEqual((await self.call_wire(k)).status_code,401);self.assertEqual(self.f.opened,0)
    async def test_session_duplicate_inflight_delete(self):
        k=await self.init();await self.ready(k);started=asyncio.Event();finish=asyncio.Event()
        async def blocked(*a,**kw):self.f.calls.append('one');started.set();await finish.wait();return self.f.result
        self.f.call_tool=blocked
        task=asyncio.create_task(self.call_wire(k))
        try:
            await asyncio.wait_for(started.wait(),3)
            self.assertEqual((await self.call_wire(k)).status_code,429)
            self.assertEqual((await self.delete(k)).status_code,204)
        finally:finish.set()
        r=await asyncio.wait_for(task,3);self.assertEqual(r.status_code,403);self.assertNotIn('result',r.json());self.assertEqual(self.f.calls,['one'])
    async def test_session_expiry_during_execution(self):
        k=await self.init();await self.ready(k)
        async def expires(*a,**kw):self.t[0]=10;return self.f.result
        self.f.call_tool=expires;r=await self.call_wire(k);self.assertEqual(r.status_code,403);self.assertNotIn('result',r.json())
    async def test_session_duplicate_initialized(self):
        k=await self.init();await self.ready(k)
        self.assertEqual((await self.call_wire(k,method='notifications/initialized',params={},rid=None)).status_code,400)
    async def test_session_capacity(self):
        self.sessions.capacity=1;self.sessions.per_identity=1;k=await self.init()
        r=await self.call_wire(method='initialize',params={'protocolVersion':PROTOCOL,'capabilities':{},'clientInfo':{'name':'test','version':'1'}})
        self.assertEqual(r.status_code,429);self.assertNotIn('mcp-session-id',r.headers)
        self.assertEqual((await self.delete(k)).status_code,204);self.assertNotEqual(await self.init(),k)
    async def test_session_cross_adapter_denied(self):
        k=await self.init();await self.ready(k)
        other=LoopbackMCP(self.host,server_id='a',sessions=self.sessions)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=other),base_url='http://127.0.0.1:8768',headers=dict(self.c.headers)) as c:
            r=await c.post('/mcp',headers={'Mcp-Session-Id':k},json={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'look'}})
            self.assertEqual(r.status_code,404);self.assertEqual(self.f.opened,0)
    async def test_session_tcp(self):
        import socket,uvicorn
        sock=socket.socket();self.addCleanup(sock.close);sock.bind(('127.0.0.1',0));sock.listen(16)
        authority=f'127.0.0.1:{sock.getsockname()[1]}'
        app=LoopbackMCP(self.host,server_id='a',authority=authority,sessions=LocalSessions())
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,proxy_headers=False,access_log=False,lifespan='off',log_level='critical'))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    if task.done(): await task;raise RuntimeError('Fixture failed')
                    await asyncio.sleep(.02)
            async with httpx.AsyncClient(base_url='http://'+authority,trust_env=False,headers={'Authorization':'Bearer '+self.token(),'Accept':'application/json, text/event-stream','MCP-Protocol-Version':PROTOCOL}) as c:
                r=await c.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':PROTOCOL,'capabilities':{},'clientInfo':{'name':'test','version':'1'}}});self.assertEqual(r.status_code,200)
                h={'Mcp-Session-Id':r.headers['mcp-session-id']}
                self.assertEqual((await c.post('/mcp',headers=h,json={'jsonrpc':'2.0','method':'notifications/initialized'})).status_code,202)
                payload={'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'look'}}
                self.assertEqual((await c.post('/mcp',headers=h,json=payload)).json()['result'],self.f.result)
                self.assertEqual((await c.delete('/mcp',headers=h)).status_code,204)
                self.assertEqual((await c.post('/mcp',headers=h,json=payload)).status_code,404)
        finally:server.should_exit=True;await asyncio.wait_for(task,5)
