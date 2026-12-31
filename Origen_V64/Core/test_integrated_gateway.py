import asyncio, json, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from gateway_security import GatewaySecurity, Grant, VerifiedAccess
from integrated_gateway import IntegratedGateway
from local_gateway import local_security
from mcp_manager import approve,preview
from capability_router import CapabilityGrants
from persistent_router import PoolPolicy
from universal_router import ServerRoute,RouteDenied,RouteFailure
from test_capability_router import RichFixture

class IntegratedTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.f=RichFixture(); self.g=RichFixture(); self.live=True; self.review=True
        self.ident=('issuer','owner','client'); self.credential='cred'
        actions=['discover','connect','capabilities','list_resources','list_templates','list_prompts']
        grants=tuple(Grant('a',a) for a in actions)+tuple(Grant('a',a,all_keys=True) for a in ['call','read_resource','discover_template','get_prompt'])
        self.sec=GatewaySecurity('issuer','aud',{self.ident:grants})
        self.r=IntegratedGateway(self.sec,[ServerRoute('a',self.f.connect,allow_all_tools=True),ServerRoute('b',self.g.connect,allow_all_tools=True)],{'a':CapabilityGrants(all_resources=True,all_templates=True,all_prompts=True)},{'a':PoolPolicy()},review_guard=lambda:self.review)
    async def asyncTearDown(self): self.assertTrue(await self.r.close())
    async def verify(self):
        return VerifiedAccess(*self.ident,frozenset({'aud'}),frozenset(),time.time()+100 if self.live else 0,self.credential)
    async def go(self,method,**p): return await self.r.dispatch(self.verify,method,p)
    async def test_discovery_and_native_call(self):
        self.assertEqual(await self.go('servers/list'),['a'])
        tools=await self.go('tools/list',server_id='a'); self.assertTrue(any(t['name']=='look' for t in tools))
        self.assertIs(await self.go('tools/call',server_id='a',name='look'),self.f.result)
        self.assertEqual(self.f.opened,1)
    async def test_resource_and_prompt_native(self):
        self.assertIs(await self.go('resources/read',server_id='a',uri='scene://a'),self.f.resource)
        self.assertIs(await self.go('prompts/get',server_id='a',name='review'),self.f.prompt)
        self.assertEqual(len(await self.go('resources/list',server_id='a')),2)
        self.assertEqual(len(await self.go('resources/templates/list',server_id='a')),1)
        self.assertEqual(len(await self.go('prompts/list',server_id='a')),2)
    async def test_unauthorized_route(self):
        with self.assertRaises(RouteDenied): await self.go('tools/call',server_id='b',name='look')
        self.assertEqual(self.g.opened,0)
    async def test_expired_no_connect(self):
        self.live=False
        with self.assertRaises(RouteDenied): await self.go('tools/call',server_id='a',name='look')
        self.assertEqual(self.f.opened,0)
    async def test_revocation_mid_operation(self):
        async def call(*a,**kw): self.sec.revoke_identity(self.ident); return self.f.result
        self.f.call_tool=call
        with self.assertRaises(RouteDenied): await self.go('tools/call',server_id='a',name='look')
    async def test_config_change_before_call(self):
        self.review=False
        with self.assertRaises(RouteDenied): await self.go('tools/call',server_id='a',name='look')
        self.assertEqual(self.f.opened,0)
    async def test_config_change_during_call(self):
        async def call(*a,**kw): self.review=False; return self.f.result
        self.f.call_tool=call
        with self.assertRaises(RouteDenied): await self.go('tools/call',server_id='a',name='look')
    async def test_remote_cannot_set_identity(self):
        with self.assertRaises(RouteFailure): await self.go('tools/call',server_id='a',name='look',principal='owner')
        self.assertEqual(self.f.opened,0)
    async def test_unsupported_operation(self):
        with self.assertRaises(RouteFailure): await self.go('sampling/createMessage',server_id='a')
    async def test_progress_native(self):
        events=[]
        async def call(name,arguments,progress_callback): await progress_callback(1,2,'native'); return self.f.result
        async def event(*a): events.append(a)
        self.f.call_tool=call
        self.assertIs(await self.r.dispatch(self.verify,'tools/call',{'server_id':'a','name':'look'},progress_callback=event),self.f.result)
        self.assertEqual(events,[(1,2,'native')])
    async def test_no_replay(self):
        async def fail(*a,**kw): self.f.calls.append('attempt'); raise RuntimeError('private')
        self.f.call_tool=fail
        with self.assertRaises(RouteFailure) as ctx: await self.go('tools/call',server_id='a',name='modify')
        self.assertNotIn('private',str(ctx.exception)); self.assertEqual(self.f.calls,['attempt'])
    async def test_closed_runtime(self):
        await self.r.close()
        with self.assertRaises(RouteDenied): await self.go('servers/list')
    async def test_reviewed_config_binding(self):
        with tempfile.TemporaryDirectory() as d:
            cfg,pol,state=Path(d)/'config.json',Path(d)/'policy.json',Path(d)/'state'
            cfg.write_text(json.dumps({'mcpServers':{'a':{'command':sys.executable}}})); pol.write_text(json.dumps({'servers':{'a':{'all_tools':True}}}))
            approve(cfg,pol,state,preview(cfg).digest)
            # Replace only the SDK connector boundary with a fixture; real manager, receipt, identity and router run together.
            with patch('integrated_gateway.v1_capability_connector',return_value=self.f.connect):
                runtime=IntegratedGateway.from_reviewed_config(self.sec,cfg,state)
            try:
                self.assertIs(await runtime.dispatch(self.verify,'tools/call',{'server_id':'a','name':'look'}),self.f.result)
                p=state/'approved.json'; p.write_text(p.read_text()+' ')
                with self.assertRaises(RouteDenied): await runtime.dispatch(self.verify,'tools/call',{'server_id':'a','name':'look'})
            finally: await runtime.close()
    async def test_local_mode_selected_server_only(self):
        security,verify=local_security('a')
        async with security.request(verify) as h:
            self.assertTrue(await security.authorize(h,'a','call','new_tool'))
            self.assertFalse(await security.authorize(h,'b','call','new_tool'))
            self.assertFalse(await security.authorize(h,'a','read_resource','scene://a'))
