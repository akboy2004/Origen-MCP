import asyncio
import unittest
from capability_router import CapabilityRouter, CapabilityGrants
from universal_router import ServerRoute, RouteDenied, RouteFailure
from test_universal_router import Fixture

class RichFixture(Fixture):
    def __init__(self):
        super().__init__(); self.resource={'contents':[{'uri':'scene://a','blob':'YWJj','mimeType':'image/png'},{'uri':'scene://a','text':'Original नमस्ते'}], '_meta':{'x':1}}
        self.prompt={'messages':[{'role':'user','content':{'type':'text','text':'Original prompt'}}]}; self.reads=[]; self.prompts=[]; self.resource_pages=0
    async def list_resources(self,cursor=None):
        self.resource_pages+=1
        if cursor is None: return {'resources':[{'uri':'scene://a','name':'A','_meta':{'x':1}}], 'nextCursor':'next'}
        return {'resources':[{'uri':'scene://b','name':'B'}]}
    async def list_resource_templates(self,cursor=None): return {'resourceTemplates':[{'uriTemplate':'scene://{id}','name':'Scene'}]}
    async def list_prompts(self,cursor=None): return {'prompts':[{'name':'review','description':'original'},{'name':'private'}]}
    async def read_resource(self,uri): self.reads.append(uri); return self.resource
    async def get_prompt(self,name,arguments): self.prompts.append((name,arguments)); return self.prompt

class CapabilityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.a=RichFixture(); self.allow=True; self.block=set()
        self.r=CapabilityRouter([ServerRoute('a',self.a.connect,tools=frozenset({'look'}))],lambda p,s,a,k: self.allow and p=='owner' and (a,k) not in self.block,grants={'a':CapabilityGrants(resources=frozenset({'scene://a'}),templates=frozenset({'scene://{id}'}),prompts=frozenset({'review'}))})
    async def test_native_resource(self): self.assertIs(await self.r.read_resource('owner','a','scene://a'),self.a.resource)
    async def test_native_prompt(self):
        self.assertIs(await self.r.get_prompt('owner','a','review',{'topic':'हिंदी'}),self.a.prompt); self.assertEqual(self.a.prompts,[('review',{'topic':'हिंदी'})])
    async def test_paginated_resource_filter(self):
        self.assertEqual(await self.r.list_resources('owner','a'),[{'uri':'scene://a','name':'A','_meta':{'x':1}}]); self.assertEqual(self.a.resource_pages,2)
    async def test_prompt_filter(self): self.assertEqual(await self.r.list_prompts('owner','a'),[{'name':'review','description':'original'}])
    async def test_template_does_not_grant_read(self):
        self.assertEqual((await self.r.list_resource_templates('owner','a'))[0]['uriTemplate'],'scene://{id}')
        with self.assertRaises(RouteDenied): await self.r.read_resource('owner','a','scene://private')
        self.assertEqual(self.a.reads,[])
    async def test_session_reuse(self):
        async with self.r.workflow('owner','a') as w:
            await w.list_tools(); await w.read_resource('scene://a'); await w.get_prompt('review'); self.assertIs(await w.call_tool('look'),self.a.result)
            self.assertEqual(self.a.opened,1); self.assertEqual(self.a.closed,0)
        self.assertEqual(self.a.closed,1)
        with self.assertRaises(RouteDenied): await w.list_tools()
    async def test_cross_task(self):
        async with self.r.workflow('owner','a') as w:
            with self.assertRaises(RouteDenied): await asyncio.create_task(w.read_resource('scene://a'))
        self.assertEqual(self.a.reads,[])
    async def test_unauthorized_no_connect(self):
        with self.assertRaises(RouteDenied): await self.r.list_prompts('guest','a')
        self.assertEqual(self.a.opened,0)
    async def test_per_resource_policy(self):
        self.block.add(('read_resource','scene://a'))
        self.assertEqual(await self.r.list_resources('owner','a'),[])
        with self.assertRaises(RouteDenied): await self.r.read_resource('owner','a','scene://a')
    async def test_revoked_result(self):
        async def read(uri): self.allow=False; return self.a.resource
        self.a.read_resource=read
        with self.assertRaises(RouteDenied): await self.r.read_resource('owner','a','scene://a')
        self.assertEqual(self.a.closed,1)
    async def test_revoked_listing(self):
        original=self.a.list_resources
        async def listing(cursor=None):
            page=await original(cursor)
            if cursor: self.block.add(('read_resource','scene://a'))
            return page
        self.a.list_resources=listing
        self.assertEqual(await self.r.list_resources('owner','a'),[])
    async def test_invalid_prompt_args(self):
        with self.assertRaises(RouteFailure): await self.r.get_prompt('owner','a','review',{'x':42})
        self.assertEqual(self.a.prompts,[])
    async def test_default_deny(self):
        r=CapabilityRouter([ServerRoute('a',self.a.connect)],lambda *a:True)
        with self.assertRaises(RouteDenied): await r.list_resources('owner','a')
    async def test_pagination_loop(self):
        async def listing(cursor=None): return {'resources':[],'nextCursor':'same'}
        self.a.list_resources=listing
        with self.assertRaises(RouteFailure): await self.r.list_resources('owner','a')
    async def test_progress_and_late_callback(self):
        events=[]; saved=[]
        async def call(name,arguments,progress_callback):
            saved.append(progress_callback); await progress_callback(1,2,'original'); return self.a.result
        async def progress(*args): events.append(args)
        self.a.call_tool=call
        async with self.r.workflow('owner','a') as w:
            await w.call_tool('look',progress_callback=progress)
            with self.assertRaises(RouteDenied): await saved[0](2,2,'late')
        self.assertEqual(events,[(1,2,'original')])
    async def test_cancellation_cleanup(self):
        ready=asyncio.Event()
        async def read(uri): ready.set(); await asyncio.Event().wait()
        self.a.read_resource=read
        t=asyncio.create_task(self.r.read_resource('owner','a','scene://a')); await ready.wait(); t.cancel()
        with self.assertRaises(asyncio.CancelledError): await t
        self.assertEqual(self.a.closed,1); self.assertEqual(self.r._pending,0)
    async def test_budget_no_truncation(self):
        r=CapabilityRouter([ServerRoute('a',self.a.connect,max_result_bytes=20)],lambda *a:True,grants={'a':CapabilityGrants(all_resources=True)})
        with self.assertRaisesRegex(RouteFailure,'no truncation'): await r.read_resource('owner','a','scene://a')
    async def test_disallowed_tool(self):
        async with self.r.workflow('owner','a') as w:
            with self.assertRaises(RouteDenied): await w.call_tool('modify')
        self.assertEqual(self.a.calls,[])
    def test_invalid_grants(self):
        with self.assertRaises(ValueError): CapabilityGrants(resources={'a'})
        with self.assertRaises(ValueError): CapabilityGrants(all_prompts=1)
        with self.assertRaises(ValueError): CapabilityRouter([ServerRoute('a',self.a.connect)],lambda *a:True,grants={'b':CapabilityGrants()})

    async def test_reported_capabilities_unchanged(self):
        caps={'resources':{'listChanged':True},'experimental':{'test':{}}}
        self.a.get_server_capabilities=lambda: caps
        async with self.r.workflow('owner','a') as w:
            self.assertIs(await w.capabilities(),caps)
    async def test_unknown_capabilities_not_fabricated(self):
        async with self.r.workflow('owner','a') as w:
            self.assertIsNone(await w.capabilities())
    async def test_v1_uri_bridge(self):
        from capability_sdk import V1CapabilitySession
        from pydantic import AnyUrl
        obj=V1CapabilitySession(self.a)
        self.assertIs(await obj.read_resource('scene://a'),self.a.resource)
        self.assertIsInstance(self.a.reads[0],AnyUrl)
        with self.assertRaises(ValueError): await obj.read_resource('https://example.com')
    async def test_v1_wrapper_version_check(self):
        from capability_sdk import v1_capability_connector
        from unittest.mock import patch
        with patch('capability_sdk._sdk_version',return_value='1.30.0'):
            async with v1_capability_connector(self.a.connect)() as session:
                self.assertIs(await session.read_resource('scene://a'),self.a.resource)
        self.assertEqual(self.a.closed,1)
        with patch('capability_sdk._sdk_version',side_effect=RuntimeError('unsupported')):
            with self.assertRaises(RuntimeError):
                async with v1_capability_connector(self.a.connect)(): pass
        self.assertEqual(self.a.opened,1)
