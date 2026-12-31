import unittest, tempfile, json, sys, time
from pathlib import Path
from contextlib import asynccontextmanager
from gateway_security import GatewaySecurity, Grant, VerifiedAccess
from mcp_manager import approve,preview
from interactive_gateway import InteractiveGateway
from universal_router import RouteDenied
class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=Path(t.name);self.cfg=p/'config.json';self.state=p/'state';policy=p/'policy.json';self.cfg.write_text(json.dumps({'mcpServers':{'a':{'command':sys.executable}}}));policy.write_text(json.dumps({'servers':{'a':{'all_tools':True}}}));approve(self.cfg,policy,self.state,preview(self.cfg).digest)
        self.ident=('issuer','owner','client');self.security=GatewaySecurity('issuer','aud',{self.ident:(Grant('a','call',all_keys=True),)});self.opened=0;self.events=[];self.native={'content':[{'type':'text','text':'unchanged'}], 'structuredContent':{'value':42},'_meta':{'ui':{'resourceUri':'ui://view'}}};self.live=True
        @asynccontextmanager
        async def factory(conn,bridge):
            self.opened+=1
            async with bridge.request():
                outer=self
                class Session:
                    async def list_tools(self):
                        with outer.assertRaises(RouteDenied):await bridge.invoke('elicitation/create',{'message':'before tool'})
                        return {'tools':[{'name':'example'}]}
                    async def call_tool(self,name,arguments):
                        outer.events.append(await bridge.invoke('elicitation/create',{'message':'during tool'}));return outer.native
                yield Session()
        self.g=InteractiveGateway(self.security,self.cfg,self.state,approved_servers=frozenset({'a'}),connector_factory=factory)
    async def verify(self):return VerifiedAccess(*self.ident,frozenset({'aud'}),frozenset(),time.time()+60 if self.live else 0,'credential')
    async def go(self):
        async def yes(*a):return True
        async def answer(p):return {'action':'accept','content':p}
        return await self.g.call(self.verify,'a','example',handlers={'elicitation/create':answer},consent=yes)
    async def test_native(self):
        self.assertIs(await self.go(),self.native);self.assertEqual(self.events,[{'action':'accept','content':{'message':'during tool'}}])
    async def test_denied(self):
        self.live=False
        with self.assertRaises(RouteDenied):await self.go()
        self.assertEqual(self.opened,0)
    async def test_config_change(self):
        self.cfg.write_text(self.cfg.read_text()+' ')
        with self.assertRaises(RouteDenied):await self.go()
        self.assertEqual(self.opened,0)
