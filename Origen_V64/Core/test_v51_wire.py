import asyncio
import base64
import hashlib
import json
import socket
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit, urlencode
import httpx
import uvicorn
import test_v46_integration as fixtures
from local_duplex import LocalDuplex
from local_session_registry import LocalSessions
from loopback_mcp_http import LoopbackMCP, PROTOCOL
from secure_interactions import InteractionPolicy, SecureInteractions, review_digest, SAMPLE, FORM
from provider_login import ProviderLogin
from reviewed_view import preview, _page
from universal_router import RouteDenied


class Wire(unittest.IsolatedAsyncioTestCase):
    setUpClass = classmethod(fixtures.StrictIntegration.setUpClass.__func__)
    asyncSetUp = fixtures.StrictIntegration.asyncSetUp
    token = fixtures.StrictIntegration.token
    verify = fixtures.StrictIntegration.verify
    dispatch = fixtures.StrictIntegration.dispatch

    async def test_view(self):
        async def yes(obj): return True
        page=await preview(self.ui,self.verify(),'a','look',yes)
        self.assertIn('sandbox=""',page)
        self.assertIn('reviewed',page)
        html=_page('<svg onload="bad()"></svg><script>bad()</script><link href="https://example.org"><p onclick="bad()">Safe</p>')
        self.assertNotIn("bad()",html)
        self.assertNotIn("example.org",html)
        self.assertIn("Safe",html)
        self.appdata["contents"][0]["text"]="changed"
        with self.assertRaises(RouteDenied): await preview(self.ui,self.verify(),'a','look',yes)

    def login(self):
        return ProviderLogin(self.s,authorize_url=fixtures.ISS+'/authorize',token_url=fixtures.ISS+'/token',
            client_id='client',redirect_uri='http://127.0.0.1:7654/callback',scopes=frozenset({'read'}))

    async def test_login(self):
        profile=self.login()
        qs=parse_qs(urlsplit(profile.begin()).query)
        callback=profile.redirect+"?"+urlencode(dict(iss=fixtures.ISS,state=qs["state"][0],code="fixture"))
        def issue(req):
            verifier=parse_qs(req.content.decode())["code_verifier"][0]
            self.assertEqual(base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("="),qs["code_challenge"][0])
            return httpx.Response(200,json={"token_type":"bearer","access_token":self.token()})
        transport=httpx.MockTransport(issue)
        client=httpx.AsyncClient(transport=transport)
        with patch("provider_login.httpx.AsyncClient",return_value=client):
            verify=await profile.finish(callback)
            self.assertEqual((await verify()).identity,fixtures.ID)
            with self.assertRaises(RouteDenied): await profile.finish(callback)
            self.active=False
            with self.assertRaises(RouteDenied): await verify()

    async def test_login_rejections(self):
        profile=self.login()
        for extra in ('&state=x','&iss=wrong','&extra=1'):
            state=parse_qs(urlsplit(profile.begin()).query)['state'][0]
            with patch('provider_login.httpx.AsyncClient') as client:
                with self.assertRaises(RouteDenied):
                    await profile.finish(profile.redirect+'?code=c&state='+state+'&iss='+fixtures.ISS+extra)
                client.assert_not_called()

    async def client(self,app,base):
        c=httpx.AsyncClient(base_url=base,transport=httpx.ASGITransport(app=app) if app else None,
            timeout=12,trust_env=False,headers={'Authorization':'Bearer '+self.token(),
            'Accept':'application/json, text/event-stream','MCP-Protocol-Version':PROTOCOL})
        self.addAsyncCleanup(c.aclose)
        return c

    async def init(self,c):
        r=await c.post('/mcp',json=dict(jsonrpc='2.0',id=1,method='initialize',
            params=dict(protocolVersion=PROTOCOL,capabilities={'sampling':{},'elicitation':{'form':{}}},clientInfo={})))
        self.assertEqual(r.status_code,200)
        h={'Mcp-Session-Id':r.headers['mcp-session-id']}
        r=await c.post('/mcp',headers=h,json=dict(jsonrpc='2.0',method='notifications/initialized'))
        self.assertEqual(r.status_code,202)
        return h

    async def test_cancel(self):
        app=LoopbackMCP(self.host,server_id='a',sessions=LocalSessions(),sse_results=True)
        c=await self.client(app,'http://127.0.0.1:8768')
        h,h2=await self.init(c),await self.init(c)
        entered,done=asyncio.Event(),asyncio.Event()
        async def wait(*a,**kw):
            entered.set()
            try: await asyncio.sleep(20)
            finally: done.set()
        self.f.call_tool=wait
        task=asyncio.create_task(c.post('/mcp',headers=h,json=dict(jsonrpc='2.0',method='tools/call',id=3,params=dict(name='look'))))
        await asyncio.wait_for(entered.wait(),5)
        msg=dict(jsonrpc='2.0',method='notifications/cancelled',params=dict(requestId=3))
        for key in (h2,h):
            self.assertEqual((await c.post('/mcp',headers=key,json=msg)).status_code,202)
            if key==h2: self.assertFalse(done.is_set())
        self.assertEqual((await asyncio.wait_for(task,3)).status_code,204)
        self.assertTrue(done.is_set())
        self.assertFalse(app._operations)
        self.assertEqual(self.s.journal.verify(),self.s.journal.checkpoint())

    async def test_tcp_duplex(self):
        from importlib.metadata import version
        if version("mcp")!="1.29.0":
            from remote_callbacks import v1_callback_connection
            from sdk_transports import _sdk_version
            _sdk_version()
            self.host.interactive.factory=v1_callback_connection
        from mcp.types import ElicitRequestFormParams
        form=ElicitRequestFormParams.model_validate(fixtures.callback_fixture.FORM)
        interaction=SecureInteractions(self.host,policies={('a','render'):InteractionPolicy(sampling=True,form_pins=frozenset({review_digest(form)}))})
        seen=[]
        async def approve(method,value):
            seen.append(method)
            return True
        duplex=LocalDuplex(interaction,approve,timeout=8)
        sock=socket.socket();self.addCleanup(sock.close)
        sock.bind(('127.0.0.1',0));sock.listen(16)
        authority='127.0.0.1:'+str(sock.getsockname()[1])
        app=LoopbackMCP(self.host,server_id='a',authority=authority,sessions=LocalSessions(),sse_results=True,duplex=duplex)
        server=uvicorn.Server(uvicorn.Config(app,proxy_headers=False,access_log=False,lifespan='off',log_level='critical'))
        runner=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(20):
                while not server.started: await asyncio.sleep(.02)
                c=await self.client(None,'http://'+authority)
                h,h2=await self.init(c),await self.init(c)
                results={SAMPLE:dict(model='fixture',role='assistant',content=dict(type='text',text='hello')),
                         FORM:dict(action='accept',content={'quality':'high'})}
                async with c.stream('POST','/mcp',headers=h,json=dict(jsonrpc='2.0',id=2,method='tools/call',params=dict(name='render'))) as res:
                    self.assertEqual(res.status_code,200)
                    final=None
                    async for line in res.aiter_lines():
                        if not line.startswith('data: '): continue
                        obj=json.loads(line[6:])
                        if 'method' not in obj:
                            final=obj
                            continue
                        reply=dict(jsonrpc='2.0',id=obj['id'],result=results[obj['method']])
                        for key,status in [(h2,400),(h,202),(h,400)]:
                            response=await c.post('/mcp',headers=key,json=reply)
                            self.assertEqual(response.status_code,status)
                    self.assertEqual(seen,[SAMPLE,FORM])
                    self.assertEqual(final['id'],2)
                    self.assertEqual(final['result']['structuredContent']['callbacks'][1]['content'],{'quality':'high'})
                    self.assertFalse(duplex.pending)
        finally:
            server.should_exit=True
            await asyncio.wait_for(runner,5)

    async def test_managed_login_revocation(self):
        from provider_login import failover_login
        from failover_session import FreshSessionFailover
        from secure_connectivity import ReviewedEndpoint,ConnectivityMonitor
        from contextlib import asynccontextmanager
        endpoint=ReviewedEndpoint(fixtures.AUD,'cloudflare-named',fixtures.ISS,fixtures.AUD)
        monitor=ConnectivityMonitor([endpoint],gate=lambda _:True,check=lambda _:'negative_probe_passed')
        f=FreshSessionFailover(monitor,{endpoint.url:self.provider},{endpoint.url:fixtures.ID},
                               confirm='ENABLE REVIEWED LOCAL FAILOVER')
        profile=self.login()
        async def browser(url):
            state=parse_qs(urlsplit(url).query)['state'][0]
            return profile.redirect+'?'+urlencode(dict(code='sample',iss=fixtures.ISS,state=state))
        client=httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,
                json={'access_token':self.token(),'token_type':'bearer'})))
        class Peer:
            async def list_tools(self):return ['sample']
        @asynccontextmanager
        async def connect():yield Peer()
        with patch('provider_login.httpx.AsyncClient',return_value=client),patch('failover_session.HttpConnector',return_value=connect):
            async with failover_login(f,{endpoint.url:profile},browser) as session:
                self.assertEqual(await session.list_tools(),['sample'])
                self.s.registry.revoke(fixtures.ID)
                with self.assertRaises(RouteDenied):await session.list_tools()

    async def test_nonfinite(self):
        app=LoopbackMCP(self.host,server_id='a',sessions=LocalSessions(),sse_results=True)
        c=await self.client(app,'http://127.0.0.1:8768')
        h=await self.init(c)
        data=b'{"jsonrpc":"2.0","method":"tools/call","id":3,"params":{"name":"look","arguments":{"n":1e400}}}'
        r=await c.post('/mcp',headers={**h,'Content-Type':'application/json'},content=data)
        self.assertEqual(r.json()['error']['code'],-32700)
