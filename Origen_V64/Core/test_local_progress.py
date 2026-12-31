"""Synthetic local wire tests. No real credentials or public networking."""
import asyncio,json,unittest
import httpx
from local_session_registry import LocalSessions
from universal_router import RouteDenied
from loopback_mcp_http import LoopbackMCP,PROTOCOL
from test_local_sse import SSETests

class ProgressTests(SSETests):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.app.stream_progress=True
    def request(self,token='p',rid=2):
        p=self.payload();p['id']=rid;p['params']['_meta']={'progressToken':token};return p
    def events(self,r):
        self.assertEqual(r.status_code,200)
        return [json.loads(x[6:]) for x in r.text.splitlines() if x.startswith('data: ')]
    async def test_progress_native(self):
        h=await self.init();events=self.events(await self.c.post('/mcp',headers=h,json=self.request()))
        self.assertEqual(events,[{'jsonrpc':'2.0','method':'notifications/progress','params':{'progressToken':'p','progress':1,'total':2,'message':'working'}},{'jsonrpc':'2.0','id':2,'result':self.f.result}]);self.assertEqual(self.f.calls,[('look',{})])
    async def test_progress_invalid_metadata(self):
        h=await self.init()
        for token in [True,None,[],{},'',2**60,'a'*257]:
            r=await self.c.post('/mcp',headers=h,json=self.request(token));self.assertEqual(r.json()['error']['code'],-32602)
        self.assertEqual(self.f.opened,0);self.assertFalse(self.app._progress_tokens)
    async def test_progress_opt_in(self):
        h=await self.init();self.app.stream_progress=False
        r=await self.c.post('/mcp',headers=h,json=self.request());self.assertEqual(r.json()['error']['code'],-32602);self.assertEqual(self.f.opened,0)
        with self.assertRaises(ValueError):LoopbackMCP(self.host,server_id='a',sessions=LocalSessions(),stream_progress=True)
    async def test_progress_invalid_and_injection(self):
        h=await self.init()
        async def work(*a,progress_callback,**k):
            for v in [float('nan'),-1,True,1,1,0,2]:await progress_callback(v,3,'नमस्ते\n\rdata: forged')
            return self.f.result
        self.f.call_tool=work;r=await self.c.post('/mcp',headers=h,json=self.request(0));e=self.events(r)
        self.assertEqual(len(e),3);self.assertEqual([x['params']['progress'] for x in e[:-1]],[1,2]);self.assertEqual(e[0]['params']['progressToken'],0);self.assertEqual(e[-1]['result'],self.f.result)
    async def test_progress_revoked(self):
        h=await self.init()
        async def work(*a,progress_callback,**k):
            await progress_callback(1,3,'first');self.s.revoke_identity(next(iter(self.grants)));await progress_callback(2,3,'secret');return self.f.result
        self.f.call_tool=work;e=self.events(await self.c.post('/mcp',headers=h,json=self.request()));self.assertEqual(len(e),1);self.assertEqual(e[0]['params']['message'],'first');self.assertFalse(self.app._progress_tokens)
    async def test_progress_duplicate_token(self):
        h=await self.init();began=asyncio.Event();release=asyncio.Event()
        async def work(*a,progress_callback,**k):
            await progress_callback(1);began.set();await release.wait();return self.f.result
        self.f.call_tool=work;task=asyncio.create_task(self.c.post('/mcp',headers=h,json=self.request()))
        try:
            await asyncio.wait_for(began.wait(),3);r=await self.c.post('/mcp',headers=h,json=self.request(rid=3));self.assertEqual(r.json()['error']['code'],-32602)
        finally:release.set();await asyncio.wait_for(task,3)
        self.assertFalse(self.app._progress_tokens)
    async def test_progress_large_final_error(self):
        h=await self.init();self.app.max_response=1024;self.f.result['content'][0]['text']='a'*2048
        e=self.events(await self.c.post('/mcp',headers=h,json=self.request()));self.assertEqual(len(e),2);self.assertIn('no truncation',e[-1]['error']['message'])
    async def test_progress_late_callback(self):
        h=await self.init();saved=[]
        async def work(*a,progress_callback,**k):saved.append(progress_callback);return self.f.result
        self.f.call_tool=work;e=self.events(await self.c.post('/mcp',headers=h,json=self.request()));self.assertEqual(len(e),1)
        # The upstream relay rejects the retired authorization handle.
        with self.assertRaises(RouteDenied):await saved[0](1)
        self.assertFalse(self.app._progress_tokens)
    async def test_progress_actual_tcp_before_completion(self):
        import socket,uvicorn
        sock=socket.socket();self.addCleanup(sock.close);sock.bind(('127.0.0.1',0));sock.listen(16);authority=f'127.0.0.1:{sock.getsockname()[1]}'
        app=LoopbackMCP(self.host,server_id='a',authority=authority,sessions=LocalSessions(),sse_results=True,stream_progress=True)
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,proxy_headers=False,access_log=False,lifespan='off',log_level='critical'))
        release=asyncio.Event()
        async def work(*a,progress_callback,**k):await progress_callback(1,2,'working');await release.wait();return self.f.result
        self.f.call_tool=work;task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(5):
                while not server.started:await asyncio.sleep(.02)
                async with httpx.AsyncClient(base_url='http://'+authority,trust_env=False,headers=self.headers) as c:
                    h=await self.init(c)
                    async with c.stream('POST','/mcp',headers=h,json=self.request()) as r:
                        lines=r.aiter_lines();self.assertEqual(await anext(lines),'event: message');first=json.loads((await anext(lines))[6:]);self.assertEqual(first['method'],'notifications/progress');self.assertFalse(release.is_set());release.set()
                        remaining=[x async for x in lines];self.assertEqual(json.loads(next(x[6:] for x in remaining if x.startswith('data: ')))['result'],self.f.result)
        finally:release.set();server.should_exit=True;await asyncio.wait_for(task,5)
