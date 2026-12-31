"""Local final-result SSE wire tests; no external network or real tokens."""
import asyncio,json,unittest
import httpx
from local_session_registry import LocalSessions
from loopback_mcp_http import LoopbackMCP,PROTOCOL
from test_assured_gateway import Tests as Fixture

class SSETests(Fixture):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.clock=[0]; self.sessions=LocalSessions(clock=lambda:self.clock[0],lifetime=10)
        self.app=LoopbackMCP(self.host,server_id='a',sessions=self.sessions,sse_results=True)
        self.headers={'Authorization':'Bearer '+self.token(),'Accept':'application/json, text/event-stream','MCP-Protocol-Version':PROTOCOL}
        self.c=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='http://127.0.0.1:8768',headers=self.headers)
        self.addAsyncCleanup(self.c.aclose)
    async def init(self,c=None):
        c=c or self.c
        r=await c.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':PROTOCOL,'capabilities':{},'clientInfo':{'name':'test','version':'1'}}})
        self.assertEqual(r.status_code,200);self.assertEqual(r.headers['content-type'],'application/json')
        h={'Mcp-Session-Id':r.headers['mcp-session-id']}
        self.assertEqual((await c.post('/mcp',headers=h,json={'jsonrpc':'2.0','method':'notifications/initialized'})).status_code,202)
        return h
    def payload(self):return {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'look'}}
    def check_event(self,r):
        self.assertEqual(r.status_code,200);self.assertTrue(r.headers['content-type'].startswith('text/event-stream'))
        lines=r.content.split(b'\n'); self.assertEqual(len(lines),4); self.assertEqual(lines[0],b'event: message');self.assertTrue(lines[1].startswith(b'data: '));self.assertEqual(lines[2:],[b'',b''])
        self.assertEqual(json.loads(lines[1][6:]),{'jsonrpc':'2.0','id':2,'result':self.f.result})
    async def test_sse_native_and_line_injection(self):
        self.f.result['content'][0]['text']='नमस्ते\n\rdata: forged\n\nid: other'
        png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGm0AAAAASUVORK5CYII='
        self.f.result['content'][1]['data']=png
        self.f.result['content'].append({'type':'image','data':png,'mimeType':'image/png'})
        h=await self.init();r=await self.c.post('/mcp',headers=h,json=self.payload());self.check_event(r)
    async def test_sse_requires_session_mode(self):
        with self.assertRaises(ValueError):LoopbackMCP(self.host,server_id='a',sse_results=True)
        with self.assertRaises(ValueError):LoopbackMCP(self.host,server_id='a',sessions=self.sessions,sse_results=1)
    async def test_sse_unauthorized_no_open(self):
        h=await self.init();h['Authorization']='Bearer invalid';r=await self.c.post('/mcp',headers=h,json=self.payload());self.assertEqual(r.status_code,401);self.assertEqual(self.f.opened,0)
    async def test_sse_expired_after_execution(self):
        h=await self.init()
        async def expires(*a,**kw):self.clock[0]=10;return self.f.result
        self.f.call_tool=expires;r=await self.c.post('/mcp',headers=h,json=self.payload());self.assertEqual(r.status_code,403);self.assertNotIn('result',r.json())
    async def test_sse_revoked_during_header_send(self):
        h=await self.init()
        async def app(scope,receive,send):
            async def wrapped(msg):
                await send(msg)
                if msg['type']=='http.response.start' and dict(msg['headers']).get(b'content-type',b'').startswith(b'text/event-stream'):
                    self.s.revoke_identity(next(iter(self.grants)))
            await self.app(scope,receive,wrapped)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://127.0.0.1:8768',headers=self.headers) as c:
            r=await c.post('/mcp',headers=h,json=self.payload());self.assertEqual(r.status_code,200);self.assertEqual(r.content,b'')
        self.assertEqual(self.app._inflight,0)
    async def test_sse_oversized_no_partial(self):
        h=await self.init();self.app.max_response=1024;self.f.result['content'][0]['text']='a'*2048
        r=await self.c.post('/mcp',headers=h,json=self.payload());self.assertIn('no truncation',r.json()['error']['message']);self.assertNotIn('result',r.json())
    async def test_sse_no_resume_or_get(self):
        h=await self.init();self.assertEqual((await self.c.get('/mcp',headers=h)).status_code,405)
        h['Last-Event-ID']='old';self.assertEqual((await self.c.post('/mcp',headers=h,json=self.payload())).status_code,400);self.assertEqual(self.f.opened,0)
    async def test_sse_transport_failure_no_second_response(self):
        h=await self.init(); events=[]
        async def broken(scope,receive,send):
            async def wrap(msg):
                events.append(msg['type'])
                if msg['type']=='http.response.body':raise OSError('Synthetic connection closed')
                await send(msg)
            await self.app(scope,receive,wrap)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=broken),base_url='http://127.0.0.1:8768',headers=self.headers) as c:
            with self.assertRaises(OSError):await c.post('/mcp',headers=h,json=self.payload())
        self.assertEqual(events,['http.response.start','http.response.body']);self.assertEqual(self.app._inflight,0);self.assertEqual(len(self.f.calls),1)
    async def test_sse_actual_tcp(self):
        import socket,uvicorn
        sock=socket.socket();self.addCleanup(sock.close);sock.bind(('127.0.0.1',0));sock.listen(16);authority=f'127.0.0.1:{sock.getsockname()[1]}'
        app=LoopbackMCP(self.host,server_id='a',authority=authority,sessions=LocalSessions(),sse_results=True)
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,proxy_headers=False,access_log=False,lifespan='off',log_level='critical'))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    if task.done():await task;raise RuntimeError('Fixture failed')
                    await asyncio.sleep(.02)
            async with httpx.AsyncClient(base_url='http://'+authority,trust_env=False,headers=self.headers) as c:
                h=await self.init(c)
                async with c.stream('POST','/mcp',headers=h,json=self.payload()) as r:
                    self.assertEqual(r.status_code,200);self.assertTrue(r.headers['content-type'].startswith('text/event-stream'))
                    lines=[line async for line in r.aiter_lines()];self.assertEqual(lines[0],'event: message');self.assertEqual(json.loads(lines[1][6:])['result'],self.f.result);self.assertEqual(lines[2],'')
                self.assertEqual((await c.delete('/mcp',headers=h)).status_code,204)
                self.assertEqual((await c.post('/mcp',headers=h,json=self.payload())).status_code,404)
        finally:server.should_exit=True;await asyncio.wait_for(task,5)
