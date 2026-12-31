import asyncio, copy, json, sys, tempfile, time, unittest
from pathlib import Path
from contextlib import asynccontextmanager
from gateway_security import GatewaySecurity, Grant, VerifiedAccess
from mcp_manager import approve,preview
from interactive_gateway import InteractiveGateway
from integrated_gateway import IntegratedGateway
from unified_host import UnifiedHost
from universal_router import ServerRoute,RouteDenied
from capability_router import CapabilityGrants
from test_capability_router import RichFixture
from secure_interactions import SecureInteractions,InteractionPolicy,review_digest,SAMPLE,FORM,MIME

FORM_DATA={'message':'Choose quality','requestedSchema':{'type':'object','properties':{'quality':{'type':'string','enum':['high','low']}},'required':['quality']}}
SAMPLE_DATA={'messages':[{'role':'user','content':{'type':'text','text':'नमस्ते'}}],'maxTokens':32}

class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);p=Path(tmp.name)
        cfg=p/'config.json';state=p/'state';pol=p/'policy.json'
        cfg.write_text(json.dumps({'mcpServers':{'a':{'command':sys.executable}}}));pol.write_text(json.dumps({'servers':{'a':{'all_tools':True}}}));approve(cfg,pol,state,preview(cfg).digest)
        self.ident=('issuer','owner','client');self.other=('issuer','other','client');self.credential='cred'
        self.sec=GatewaySecurity('issuer','aud',{i:(Grant('a','call',all_keys=True),Grant('a','discover'),Grant('a','connect'),Grant('a','read_resource',all_keys=True),Grant('a','list_resources')) for i in (self.ident,self.other)})
        self.calls=[];self.responses=[];self.approvals=[];self.params=[(FORM,copy.deepcopy(FORM_DATA))];self.answer={'action':'accept','content':{'quality':'high'}};self.opened=0
        self.fixture=RichFixture();self.native=self.fixture.result
        self.appdata={'contents':[{'uri':'ui://app/view','mimeType':MIME,'text':'<html>reviewed</html>','_meta':{'ui':{'csp':{}}}}]}
        self.fixture.resource=self.appdata
        async def tools(cursor=None):return {'tools':[{'name':'example','_meta':{'ui':{'resourceUri':'ui://app/view'}}}]}
        self.fixture.list_tools=tools
        @asynccontextmanager
        async def factory(conn,bridge):
            self.opened+=1
            async with bridge.request():
                outer=self
                class Session:
                    async def list_tools(self):return {'tools':[{'name':'example'}]}
                    async def call_tool(self,name,arguments):
                        for m,p in outer.params:outer.responses.append(await bridge.invoke(m,p))
                        return outer.native
                yield Session()
        inter=InteractiveGateway(self.sec,cfg,state,approved_servers=frozenset({'a'}),connector_factory=factory)
        ordinary=IntegratedGateway(self.sec,[ServerRoute('a',self.fixture.connect,allow_all_tools=True)],{'a':CapabilityGrants(all_resources=True)},{})
        self.host=UnifiedHost(ordinary,interactive=inter);self.addAsyncCleanup(self.host.close)
    async def verify(self):return VerifiedAccess(*self.ident,frozenset({'aud'}),frozenset(),time.time()+60,self.credential)
    def build(self,policy=None,appdata=None):
        return SecureInteractions(self.host,policies={('a','example'):policy or InteractionPolicy(sampling=True,form_pins=frozenset({review_digest(FORM_DATA)}),max_sample_tokens=64,total_sample_tokens=64)},app_pins={('a','example'):review_digest(self.appdata if appdata is None else appdata)})
    async def consent(self,m,p):self.approvals.append((m,p));return True
    async def handler(self,p):self.calls.append(p);return self.answer
    async def sample(self,p):self.calls.append(p);return {'role':'assistant','content':{'type':'text','text':'native'},'model':'fixture'}
    async def call(self,g=None,consent=None,negotiated=None):
        return await (g or self.build()).call(self.verify,'a','example',{},negotiated=frozenset({FORM,SAMPLE}) if negotiated is None else negotiated,handlers={FORM:self.handler,SAMPLE:self.sample},consent=consent or self.consent)
    async def app(self,g=None,consent=None):
        async def yes(p):return True
        return await (g or self.build()).app(self.verify,'a','example',negotiated_mime_types=frozenset({MIME}),consent=consent or yes)
    async def test_reviewed_form_and_native_result(self):
        self.assertIs(await self.call(),self.native);self.assertIs(self.responses[0],self.answer);self.assertEqual(self.calls,[FORM_DATA]);self.assertEqual(self.approvals,[(FORM,FORM_DATA)])
    async def test_sampling_native(self):
        self.params=[(SAMPLE,copy.deepcopy(SAMPLE_DATA))];self.assertIs(await self.call(),self.native);self.assertEqual(self.responses[0]['content']['text'],'native')
    async def test_form_changed(self):
        self.params[0][1]['message']='Send password'
        with self.assertRaises(RouteDenied):await self.call()
        self.assertFalse(self.calls);self.assertFalse(self.approvals)
    async def test_free_text_even_if_pinned(self):
        f=copy.deepcopy(FORM_DATA);del f['requestedSchema']['properties']['quality']['enum'];self.params=[(FORM,f)]
        with self.assertRaises(RouteDenied):await self.call(self.build(InteractionPolicy(form_pins=frozenset({review_digest(f)}))))
        self.assertFalse(self.calls)
    async def test_url_mode(self):
        f={'mode':'url','url':'https://example.invalid','message':'go'};self.params=[(FORM,f)]
        with self.assertRaises(RouteDenied):await self.call(self.build(InteractionPolicy(form_pins=frozenset({review_digest(f)}))))
        self.assertFalse(self.calls)
    async def test_response_injection(self):
        self.answer['content']['secret']='synthetic'
        with self.assertRaises(RouteDenied):await self.call()
        self.assertFalse(self.responses)
    async def test_callback_consent_denied(self):
        async def no(*a):return False
        with self.assertRaises(RouteDenied):await self.call(consent=no)
        self.assertFalse(self.calls)
    async def test_mutated_during_consent(self):
        async def mutate(m,p):self.params[0][1]['message']='changed';return True
        with self.assertRaises(RouteDenied):await self.call(consent=mutate)
        self.assertFalse(self.calls)
    async def test_revoked_during_consent(self):
        async def revoke(*a):self.sec.revoke_identity(self.ident);return True
        with self.assertRaises(RouteDenied):await self.call(consent=revoke)
        self.assertFalse(self.calls)
    async def test_sampling_external_context(self):
        self.params=[(SAMPLE,{**SAMPLE_DATA,'includeContext':'allServers'})]
        with self.assertRaises(RouteDenied):await self.call()
        self.assertFalse(self.calls)
    async def test_sampling_tools(self):
        self.params=[(SAMPLE,{**SAMPLE_DATA,'tools':[{'name':'unknown'}]})]
        with self.assertRaises(RouteDenied):await self.call()
        self.assertFalse(self.calls)
    async def test_sampling_budget(self):
        self.params=[(SAMPLE,copy.deepcopy(SAMPLE_DATA)) for _ in range(3)]
        with self.assertRaises(RouteDenied):await self.call()
        self.assertEqual(len(self.calls),2)
    async def test_no_negotiation(self):
        with self.assertRaises(RouteDenied):await self.call(negotiated=frozenset())
        self.assertEqual(self.opened,0)
    async def test_app_exact(self):self.assertIs(await self.app(),self.appdata)
    async def test_app_changed(self):
        g=self.build();self.appdata['contents'][0]['text']+='changed'
        with self.assertRaises(RouteDenied):await self.app(g)
    async def test_app_external_permission(self):
        self.appdata['contents'][0]['_meta']['ui']['csp']={'connectDomains':['https://example.invalid']}
        with self.assertRaises(RouteDenied):await self.app()
    async def test_app_revocation(self):
        async def revoke(p):self.sec.revoke_identity(self.ident);return True
        with self.assertRaises(RouteDenied):await self.app(consent=revoke)
    async def test_app_identity_switch(self):
        async def switch(p):self.ident=self.other;return True
        with self.assertRaises(RouteDenied):await self.app(consent=switch)
    async def test_app_resource_changed_at_consent(self):
        async def change(p):self.fixture.resource=copy.deepcopy(self.appdata);self.fixture.resource['contents'][0]['text']='changed';return True
        with self.assertRaises(RouteDenied):await self.app(consent=change)
