"""Strict managed integration tests; no real tokens or external access."""
import asyncio, json, socket, sys, tempfile, time, unittest, os
from contextlib import asynccontextmanager
from pathlib import Path
from importlib.metadata import version, PackageNotFoundError
from datetime import timedelta
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from assured_gateway import AssuredManagedSecurity
from oauth_access_verifier import JWTAccessVerifier
from persistent_audit import AuditJournal
from managed_enrollment import EnrollmentRegistry
from gateway_security import Grant, VerifiedAccess
from unified_host import UnifiedHost
from integrated_gateway import IntegratedGateway
from universal_router import ServerRoute, RouteDenied, RouteFailure, UniversalRouter
from capability_router import CapabilityGrants
from secure_interactions import SecureInteractions, InteractionPolicy, review_digest, MIME, SAMPLE, FORM
from mcp_manager import approve, preview
from protocol_extensions import ExtensionGateway, VERSION, TASK_EXTENSION
from recovered_mutations import MutableRecovery
from test_auth_assurance import ISS, AUD, ID, claims, policy
from test_capability_router import RichFixture
from loopback_mcp_http import LoopbackMCP, PROTOCOL
from local_session_registry import LocalSessions
from sdk_smoke_fixture import CONTENT, STRUCT
from sdk_transports import guarded_http_factory, StdioConnector
from interactive_gateway import InteractiveGateway
import sdk_callback_fixture_v46 as callback_fixture

OTHER=(ISS,'other','client')
class StrictIntegration(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        cls.pem=cls.key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo)
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        r=EnrollmentRegistry(self.root/'registry.db',create=True);self.addCleanup(r.close)
        j=AuditJournal(self.root/'audit.db',b'x'*32,create=True);self.addCleanup(j.close)
        self.active=True
        async def active(t):return self.active
        self.provider=JWTAccessVerifier(ISS,AUD,{'key':self.pem},active_check=active,assurance_policy=policy())
        grants={i:(Grant('a','discover'),Grant('a','connect'),Grant('a','call',keys=frozenset({'look','render'})),Grant('a','read_resource',keys=frozenset({'ui://app/view'})),Grant('a','list_resources'),Grant('a','list_prompts'),Grant('a','get_prompt',keys=frozenset({'review'}))) for i in (ID,OTHER)}
        self.s=AssuredManagedSecurity(ISS,AUD,grants,provider_verifier=self.provider,registry=r,journal=j)
        for i in grants:self.s.register_local(i,consent_ref='fixture',expires_at=time.time()+600);self.s.approve_local(i)
        self.s.resume()
        self.f=RichFixture()
        self.appdata={'contents':[{'uri':'ui://app/view','mimeType':MIME,'text':'<html>reviewed</html>'}]}
        self.f.resource=self.appdata
        async def list_tools(cursor=None):return {'tools':[{'name':'look','inputSchema':{'type':'object','properties':{}},'_meta':{'ui':{'resourceUri':'ui://app/view'}}}]}
        self.f.list_tools=list_tools
        async def list_resources(cursor=None):return {'resources':[{'uri':'ui://app/view','name':'Reviewed fixture','mimeType':MIME}]}
        self.f.list_resources=list_resources
        cfg=self.root/'config.json';pol=self.root/'policy.json';state=self.root/'state'
        cfg.write_text(json.dumps({'mcpServers':{'a':{'command':sys.executable,'args':['-I',str(Path(callback_fixture.__file__).resolve())]}}}))
        pol.write_text(json.dumps({'servers':{'a':{'tools':['render']}}}))
        approve(cfg,pol,state,preview(cfg).digest)
        self.opened=0; self.events=[]
        class Peer:
            async def list_tools(self):return {'tools':[{'name':'render'}]}
        @asynccontextmanager
        async def connect(_):
            self.opened+=1;yield Peer()
        self.g=ExtensionGateway(self.s,cfg,state,only='a',connector=connect)
        private=self.root/'private';private.mkdir(mode=0o700)
        self.rec=MutableRecovery(self.g,private,b'k'*32,upstream_epoch='fixture',durable_upstream_reviewed=True)
        # Exact installed SDK acceptance path, isolated synthetic STDIO peer.
        # No production connector version gate is relaxed.
        @asynccontextmanager
        async def sdk_fixture_factory(conn,bridge):
            if version('mcp')!='1.29.0' or type(conn) is not StdioConnector:raise RuntimeError('Exact local fixture profile required')
            self.assertEqual(conn.args,('-I',str(Path(callback_fixture.__file__).resolve())))
            from mcp import ClientSession,StdioServerParameters
            from mcp.client.stdio import stdio_client
            from mcp.types import ErrorData
            async with bridge.request():
                params=StdioServerParameters(command=conn.executable(),args=list(conn.args))
                with open(os.devnull,'w') as err:
                    async with stdio_client(params,errlog=err) as streams:
                        async with ClientSession(*streams,**bridge.sdk_kwargs(ErrorData)) as session:
                            await session.initialize();yield session
        interactive=InteractiveGateway(self.s,cfg,state,approved_servers=frozenset({'a'}),connector_factory=sdk_fixture_factory)
        self.host=UnifiedHost(IntegratedGateway(self.s,[ServerRoute('a',self.f.connect,tools=frozenset({'look'}))],{'a':CapabilityGrants(resources=frozenset({'ui://app/view'}),prompts=frozenset({'review'}))},{}),interactive=interactive,extensions={'a':self.g},recovery={'a':self.rec});self.addAsyncCleanup(self.host.close)
        self.ui=SecureInteractions(self.host,policies={},app_pins={('a','look'):review_digest(self.appdata)})
        self.kw={'protocol':VERSION,'extensions':{TASK_EXTENSION},'dispatch':self.dispatch}
    def token(self,**patch):return jwt.encode(claims(**patch),self.key,algorithm='RS256',headers={'typ':'at+jwt','kid':'key'})
    def verify(self,**patch):return self.s.bind_token(self.token(**patch))
    async def dispatch(self,s,method,p):
        self.events.append(method)
        if method=='tools/call':return {'resultType':'task','taskId':'task','status':'working'}
        if method=='tasks/get':return {'resultType':'complete','taskId':'task','status':'input_required','inputRequests':{'ask':{}}}
        return {}
    async def start(self):
        _,handle=await self.host.start_task(self.verify(),'a','render',{},**self.kw)
        return handle
    async def app(self,consent=None,verify=None):
        async def yes(_):return True
        return await self.ui.app(verify or self.verify(),'a','look',negotiated_mime_types=frozenset({MIME}),consent=consent or yes)
    async def test_strict_app_native(self):
        self.assertIs(await self.app(),self.appdata)
        self.assertEqual(self.f.reads,['ui://app/view']*2)
    async def test_app_pause_resume_during_consent(self):
        async def pause(_):self.s.pause();self.s.resume();return True
        with self.assertRaises(RouteDenied):await self.app(pause)
        self.assertEqual(len(self.f.reads),1)
    async def test_app_provider_revokes(self):
        async def revoke(_):self.active=False;return True
        with self.assertRaises(RouteDenied):await self.app(revoke)
        self.assertEqual(len(self.f.reads),1)
    async def test_app_forged_callback(self):
        async def forged():return VerifiedAccess(*ID,frozenset({AUD}),frozenset({'read'}),time.time()+300,'fake')
        with self.assertRaises(RouteDenied):await self.app(verify=forged)
        self.assertEqual(self.f.opened,0)
    async def test_poll_and_mutate_refreshed_token(self):
        h=await self.start();fresh=self.verify(jti='refresh')
        self.assertEqual((await self.host.poll(fresh,'a',h,**self.kw))['taskId'],'task')
        await self.host.mutate(fresh,'a',h,action='update',responses={'ask':{}},**self.kw)
        with self.assertRaises(RouteDenied):await self.host.mutate(fresh,'a',h,action='update',responses={'ask':{}},**self.kw)
        self.assertEqual(self.events.count('tasks/update'),1)
    async def test_foreign_owner_blocked_before_connect(self):
        h=await self.start();v=self.verify(sub='other')
        with self.assertRaises(RouteDenied):await self.host.poll(v,'a',h,**self.kw)
        with self.assertRaises(RouteDenied):await self.host.mutate(v,'a',h,action='cancel',**self.kw)
        self.assertEqual(self.opened,1)
    async def test_revoked_task_before_connect(self):
        h=await self.start();self.s.revoke_identity(ID)
        with self.assertRaises(RouteDenied):await self.host.poll(self.verify(),'a',h,**self.kw)
        self.assertEqual(self.opened,1)
    async def test_pinned_credential_cannot_survive_epoch(self):
        pinned=await self.s.pin_operation(self.verify())
        self.s.pause();self.s.resume()
        with self.assertRaises(RouteDenied):await self.host.dispatch(pinned,'tools/call',{'server_id':'a','name':'look'})
        self.assertEqual(self.f.opened,0)
    async def test_actual_sdk_http_progress(self):
        try:sdk=version('mcp')
        except PackageNotFoundError:self.skipTest('Official MCP SDK not installed')
        if sdk!='1.29.0':self.skipTest('V46 exact SDK acceptance profile: 1.29.0')
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client
        import uvicorn
        sock=socket.socket();self.addCleanup(sock.close);sock.bind(('127.0.0.1',0));sock.listen(16);authority=f'127.0.0.1:{sock.getsockname()[1]}'
        app=LoopbackMCP(self.host,server_id='a',authority=authority,groups=frozenset({'tools','resources','prompts'}),sessions=LocalSessions(),sse_results=True,stream_progress=True)
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,proxy_headers=False,access_log=False,lifespan='off',log_level='critical'))
        release=asyncio.Event();received=[]
        self.f.result={'content':CONTENT,'structuredContent':STRUCT,'isError':False,'_meta':{'fixture':True}}
        async def work(*a,progress_callback,**k):
            await progress_callback(1,2,'working');await release.wait();return self.f.result
        self.f.call_tool=work
        async def progress(p,total,message):
            received.append((p,total,message));release.set()
        runner=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(12):
                while not server.started:
                    if runner.done():await runner;raise RuntimeError('Server exited')
                    await asyncio.sleep(.02)
                url='http://'+authority+'/mcp'
                # Direct local SDK client test, not the >=1.30 production connector.
                async with streamablehttp_client(url,headers={'Authorization':'Bearer '+self.token()},httpx_client_factory=guarded_http_factory(url)) as streams:
                    async with ClientSession(streams[0],streams[1],read_timeout_seconds=timedelta(seconds=5)) as session:
                        init=await session.initialize()
                        self.assertEqual(init.protocolVersion,PROTOCOL)
                        self.assertEqual([t.name for t in (await session.list_tools()).tools],['look'])
                        self.assertEqual([str(r.uri) for r in (await session.list_resources()).resources],['ui://app/view'])
                        from pydantic import AnyUrl
                        res=await session.read_resource(AnyUrl('ui://app/view'))
                        self.assertEqual(res.model_dump(mode='json',by_alias=True,exclude_none=True),self.appdata)
                        self.assertEqual([p.name for p in (await session.list_prompts()).prompts],['review'])
                        prompt=await session.get_prompt('review',{})
                        self.assertEqual(prompt.model_dump(mode='json',by_alias=True,exclude_none=True),self.f.prompt)
                        result=await session.call_tool('look',{},progress_callback=progress)
                        self.assertEqual(received,[(1,2,'working')])
                        self.assertEqual(result.model_dump(mode='json',by_alias=True,exclude_none=True),self.f.result)
        finally:
            release.set();server.should_exit=True;await asyncio.wait_for(runner,5)
        self.assertEqual(len(app.sessions._entries),0)

    async def callback_call(self,deny=False,revoke=False):
        try:sdk=version('mcp')
        except PackageNotFoundError:self.skipTest('Official MCP SDK not installed')
        if sdk!='1.29.0':self.skipTest('Exact SDK acceptance profile')
        from mcp.types import CreateMessageResult,TextContent,ElicitResult,ElicitRequestFormParams
        form=ElicitRequestFormParams.model_validate(callback_fixture.FORM)
        interaction=SecureInteractions(self.host,policies={('a','render'):InteractionPolicy(sampling=True,form_pins=frozenset({review_digest(form)}))})
        approved=[];handled=[]
        async def consent(method,params):
            approved.append(method)
            if revoke:self.s.revoke_identity(ID)
            return not deny
        async def sample(params):
            handled.append(SAMPLE)
            return CreateMessageResult(role='assistant',content=TextContent(type='text',text='Synthetic response'),model='fixture')
        async def elicit(params):
            handled.append(FORM)
            return ElicitResult(action='accept',content={'quality':'high'})
        async def call():
            return await interaction.call(self.verify(),'a','render',{},negotiated=frozenset({SAMPLE,FORM}),handlers={SAMPLE:sample,FORM:elicit},consent=consent)
        async with asyncio.timeout(12):
            if revoke:
                with self.assertRaises(RouteDenied):await call()
                self.assertFalse(handled)
                return
            result=await call()
        if deny:
            self.assertTrue(result.isError);self.assertEqual(approved,[SAMPLE]);self.assertFalse(handled)
        else:
            self.assertFalse(result.isError);self.assertEqual(approved,[SAMPLE,FORM]);self.assertEqual(handled,approved)
            self.assertEqual(result.structuredContent['callbacks'][1]['content'],{'quality':'high'})
    async def test_sdk_actual_reverse_sampling_and_form(self):await self.callback_call()
    async def test_sdk_actual_reverse_consent_denied(self):await self.callback_call(deny=True)
    async def test_sdk_actual_reverse_revocation(self):await self.callback_call(revoke=True)

    async def test_grouped_denial_preserved(self):
        @asynccontextmanager
        async def connect():
            raise ExceptionGroup('synthetic',[RouteDenied('private')])
            yield None
        r=UniversalRouter([ServerRoute('a',connect,tools=frozenset({'look'}))],lambda *a:True)
        with self.assertRaisesRegex(RouteDenied,'Authorization required'):await r.call_tool('fixture','a','look')
    async def test_grouped_mixed_failure_not_retried(self):
        attempts=[]
        @asynccontextmanager
        async def connect():
            attempts.append(1)
            raise ExceptionGroup('synthetic',[RouteDenied('private'),OSError('private')])
            yield None
        r=UniversalRouter([ServerRoute('a',connect,tools=frozenset({'look'}))],lambda *a:True)
        with self.assertRaises(RouteFailure) as error:await r.call_tool('fixture','a','look')
        self.assertNotIn('private',str(error.exception));self.assertEqual(len(attempts),1)
