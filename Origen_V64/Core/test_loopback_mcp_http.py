import json
import unittest
import httpx
from loopback_mcp_http import LoopbackMCP, PROTOCOL
from test_assured_gateway import Tests as AssuredFixture
from pydantic import BaseModel, Field, ConfigDict

class WireTests(AssuredFixture):
    # Inherited security tests also exercise the same construction.
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.app=LoopbackMCP(self.host,server_id='a')
        self.c=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='http://127.0.0.1:8768',headers={'Authorization':'Bearer '+self.token(),'Accept':'application/json, text/event-stream','MCP-Protocol-Version':PROTOCOL})
        self.addAsyncCleanup(self.c.aclose)
    async def send(self,method='tools/call',params=None,**kw):
        return await self.c.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':method,'params':{'name':'look'} if params is None else params},**kw)
    async def test_wire_initialize(self):
        r=await self.send('initialize',{'protocolVersion':PROTOCOL,'capabilities':{},'clientInfo':{'name':'test','version':'1'}})
        self.assertEqual(r.status_code,200); self.assertEqual(r.json()['result']['capabilities'],{'tools':{}})
        self.assertNotIn('mcp-session-id',r.headers)
        self.assertEqual(self.f.opened,0)
    async def test_wire_ordered_native(self):
        self.f.result['content'].append({'type':'image','data':'ZGVm','mimeType':'image/png'})
        r=await self.send();self.assertEqual(r.status_code,200);self.assertEqual(r.json()['result'],self.f.result);self.assertEqual(len(self.f.calls),1)
    async def test_wire_typed_result(self):
        class Typed(BaseModel):
            model_config=ConfigDict(extra='allow')
            content:list; structured:dict=Field(alias='structuredContent'); meta:dict=Field(alias='_meta')
        fixture=self.f.result
        self.f.result=Typed.model_validate(fixture)
        r=await self.send();self.assertEqual(r.json()['result'],fixture)
    async def test_wire_filtered_discovery(self):
        r=await self.send('tools/list',{}); self.assertEqual([x['name'] for x in r.json()['result']['tools']],['look'])
    async def test_wire_no_token(self):
        r=await self.send(headers={'Authorization':''});self.assertEqual(r.status_code,401); self.assertEqual(self.f.opened,0)
    async def test_wire_wrong_assurance(self):
        r=await self.send(headers={'Authorization':'Bearer '+self.token(acr='weak')}); self.assertEqual(r.status_code,401);self.assertEqual(self.f.opened,0)
    async def test_wire_revoke(self):
        self.s.revoke_identity(next(iter(self.grants)));r=await self.send();self.assertEqual(r.status_code,401);self.assertEqual(self.f.opened,0)
    async def test_wire_revocation_during_execution(self):
        async def call(*a,**kw):self.active=False;return self.f.result
        self.f.call_tool=call
        r=await self.send();self.assertEqual(r.status_code,403);self.assertNotIn('structuredContent',r.text)
    async def test_wire_origin_and_proxy(self):
        for h in ({'Origin':'https://evil.invalid'},{'Host':'evil.invalid'},{'X-Forwarded-For':'192.0.2.5'},{'Mcp-Session-Id':'stale'}):
            r=await self.send(headers=h);self.assertIn(r.status_code,(400,403));self.assertEqual(self.f.opened,0)
    async def test_wire_nonlocal(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app,client=('192.0.2.5',1234)),base_url=str(self.c.base_url)) as c:
            self.assertEqual((await c.post('/mcp')).status_code,403)
    async def test_wire_unsupported_methods(self):
        r=await self.send('sampling/createMessage',{});self.assertEqual(r.json()['error']['code'],-32601)
        self.assertEqual((await self.c.get('/mcp')).status_code,405)
        self.assertEqual(self.f.opened,0)
    async def test_wire_route_injection(self):
        r=await self.send(params={'name':'look','server_id':'other'});self.assertEqual(r.json()['error']['code'],-32602);self.assertEqual(self.f.opened,0)
    async def test_wire_bad_json(self):
        r=await self.c.post('/mcp',content='{"jsonrpc":"2.0","id":1,"id":2,"method":"tools/call"}',headers={'Content-Type':'application/json'});self.assertEqual(r.json()['error']['code'],-32700)
        self.assertEqual(self.f.opened,0)
    async def test_wire_oversize(self):
        self.app.max_request=1024
        r=await self.send(params={'name':'look','arguments':{'x':'z'*2048}}); self.assertEqual(r.status_code,413); self.assertEqual(self.f.opened,0)
    async def test_wire_result_budget_no_truncation(self):
        self.app.max_response=1024; self.f.result['content'][0]['text']='z'*2048
        r=await self.send();self.assertIn('no truncation',r.json()['error']['message']);self.assertNotIn('result',r.json());self.assertEqual(len(self.f.calls),1)
    async def test_wire_version(self):
        r=await self.send(headers={'MCP-Protocol-Version':'2026-07-28'}); self.assertEqual(r.status_code,400);self.assertEqual(self.f.opened,0)
    async def test_wire_notification(self):
        r=await self.c.post('/mcp',json={'jsonrpc':'2.0','method':'notifications/initialized'});self.assertEqual(r.status_code,202);self.assertEqual(r.content,b'')
    async def test_wire_no_redirect_or_auto_retry(self):
        async def fail(*args,**kwargs):self.f.calls.append('one');raise RuntimeError('SECRET')
        self.f.call_tool=fail;r=await self.send();self.assertEqual(len(self.f.calls),1); self.assertNotIn('SECRET',r.text)

    async def test_wire_verified_scope_change(self):
        from dataclasses import replace
        original=self.provider.verify; n=0
        async def changed(token):
            nonlocal n
            n+=1; result=await original(token)
            return replace(result,scopes=frozenset({'read','unexpected'})) if n>1 else result
        self.provider.verify=changed
        r=await self.send();self.assertEqual(r.status_code,403);self.assertEqual(self.f.opened,0)
    async def test_wire_epoch_changed_after_result(self):
        original=self.host.dispatch
        async def changed(*a,**kw):
            result=await original(*a,**kw);self.s.pause();self.s.resume();return result
        self.host.dispatch=changed
        r=await self.send();self.assertEqual(r.status_code,403);self.assertNotIn('structuredContent',r.text)

    async def test_wire_actual_tcp_fixture(self):
        import asyncio, socket, uvicorn
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        self.addCleanup(sock.close)
        sock.bind(('127.0.0.1',0)); sock.listen(16)
        authority=f'127.0.0.1:{sock.getsockname()[1]}'
        app=LoopbackMCP(self.host,server_id='a',authority=authority)
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,proxy_headers=False,access_log=False,lifespan='off',log_level='critical'))
        runner=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    if runner.done(): await runner;raise RuntimeError('Test server exited')
                    await asyncio.sleep(.02)
            async with httpx.AsyncClient(base_url='http://'+authority,trust_env=False,headers={'Accept':'application/json, text/event-stream','MCP-Protocol-Version':PROTOCOL}) as c:
                payload={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'look'}}
                self.assertEqual((await c.post('/mcp',json=payload)).status_code,401)
                r=await c.post('/mcp',json=payload,headers={'Authorization':'Bearer '+self.token()})
                self.assertEqual(r.status_code,200);self.assertEqual(r.json()['result'],self.f.result)
        finally:
            server.should_exit=True
            await asyncio.wait_for(runner,5)

class ResourceWireTests(unittest.IsolatedAsyncioTestCase):
    async def test_wire_resources_and_prompts(self):
        import tempfile,time,jwt
        from pathlib import Path
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
        from test_auth_assurance import ISS,AUD,ID,claims,policy
        from gateway_security import Grant
        from managed_enrollment import EnrollmentRegistry
        from persistent_audit import AuditJournal
        from assured_gateway import AssuredManagedSecurity
        from oauth_access_verifier import JWTAccessVerifier
        from integrated_gateway import IntegratedGateway
        from unified_host import UnifiedHost
        from universal_router import ServerRoute
        from capability_router import CapabilityGrants
        from test_capability_router import RichFixture
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        pem=key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo)
        async def active(t):return True
        with tempfile.TemporaryDirectory() as d:
            r=EnrollmentRegistry(Path(d)/'r.db',create=True);self.addCleanup(r.close)
            j=AuditJournal(Path(d)/'a.db',b'x'*32,create=True);self.addCleanup(j.close)
            provider=JWTAccessVerifier(ISS,AUD,{'key':pem},active_check=active,assurance_policy=policy())
            grants={ID:tuple(Grant('a',x) for x in ('discover','connect','list_resources','list_templates','list_prompts'))+(Grant('a','read_resource',keys=frozenset({'scene://a'})),Grant('a','discover_template',keys=frozenset({'scene://{id}'})),Grant('a','get_prompt',keys=frozenset({'review'})))}
            s=AssuredManagedSecurity(ISS,AUD,grants,provider_verifier=provider,registry=r,journal=j)
            s.register_local(ID,consent_ref='fixture',expires_at=time.time()+600);s.approve_local(ID);s.resume()
            f=RichFixture();host=UnifiedHost(IntegratedGateway(s,[ServerRoute('a',f.connect)],{'a':CapabilityGrants(resources=frozenset({'scene://a'}),templates=frozenset({'scene://{id}'}),prompts=frozenset({'review'}))},{}))
            try:
                app=LoopbackMCP(host,server_id='a',groups=frozenset({'resources','prompts'}))
                token=jwt.encode(claims(),key,algorithm='RS256',headers={'typ':'at+jwt','kid':'key'})
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://127.0.0.1:8768',headers={'Authorization':'Bearer '+token,'Accept':'application/json, text/event-stream','MCP-Protocol-Version':PROTOCOL}) as c:
                    async def call(m,p):return (await c.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':m,'params':p})).json()
                    self.assertEqual((await call('resources/list',{}))['result']['resources'],[{'uri':'scene://a','name':'A','_meta':{'x':1}}])
                    self.assertEqual((await call('resources/templates/list',{}))['result']['resourceTemplates'],[{'uriTemplate':'scene://{id}','name':'Scene'}])
                    self.assertEqual((await call('resources/read',{'uri':'scene://a'}))['result'],f.resource)
                    self.assertIn('error',await call('resources/read',{'uri':'scene://private'}))
                    self.assertEqual((await call('prompts/list',{}))['result']['prompts'],[{'name':'review','description':'original'}])
                    self.assertEqual((await call('prompts/get',{'name':'review','arguments':{'topic':'नमस्ते'}}))['result'],f.prompt)
            finally:await host.close()
