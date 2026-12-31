import asyncio, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import asynccontextmanager
from mcp_manager import preview, approve, rollback, build_routes, status, dashboard, probe, ConfigError

class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.cfg=self.root/'config.json'; self.pol=self.root/'policy.json'; self.state=self.root/'state'
        self.data={'mcpServers':{'local':{'command':sys.executable,'args':['-m','demo'],'env':{'MODE':'safe','TOKEN':'${env:DEMO_TOKEN}'}},'remote':{'type':'http','url':'https://example.invalid/mcp','headers':{'Authorization':'Bearer ${env:REMOTE_TOKEN}'}}}}
        self.write(); self.pol.write_text(json.dumps({'servers':{'local':{'all_tools':True,'all_resources':True,'all_prompts':True,'pool':True,'timeout':500},'remote':{'tools':['read']}}}))
    def write(self): self.cfg.write_text(json.dumps(self.data))
    def ok(self): return approve(self.cfg,self.pol,self.state,preview(self.cfg).digest)
    def test_preview_no_execution_no_secret(self):
        with patch('mcp_manager.StdioConnector',side_effect=AssertionError),patch('mcp_manager.HttpConnector',side_effect=AssertionError):
            s=json.dumps(preview(self.cfg).summary()); self.assertNotIn('DEMO_TOKEN',s); self.assertNotIn('example.invalid',s); self.assertNotIn(sys.executable,s)
    def test_approval_only_no_execution(self):
        with patch('mcp_manager.StdioConnector',side_effect=AssertionError): self.assertFalse(self.ok()['executed'])
        self.assertTrue(status(self.cfg,self.state)['approval_current'])
    def test_no_approval(self):
        with self.assertRaises(ConfigError): build_routes(self.cfg,self.state)
    def test_wrong_digest(self):
        with self.assertRaises(ConfigError): approve(self.cfg,self.pol,self.state,'0'*64)
    def test_changed_config_denied(self):
        self.ok(); self.data['mcpServers']['local']['args'].append('changed'); self.write()
        with self.assertRaises(ConfigError): build_routes(self.cfg,self.state)
        self.assertFalse(status(self.cfg,self.state)['approval_current'])
    def test_restore_receipt_requires_matching_config(self):
        first=self.cfg.read_bytes(); self.ok(); self.data['mcpServers']['local']['args'].append('next'); self.write(); self.ok()
        with self.assertRaises(ConfigError): rollback(self.cfg,self.state)
        self.cfg.write_bytes(first); self.assertTrue(rollback(self.cfg,self.state)['restored']); self.assertTrue(status(self.cfg,self.state)['approval_current'])
    def test_full_permission_and_route_config(self):
        self.ok(); routes,caps,pools=build_routes(self.cfg,self.state,env={'DEMO_TOKEN':'secret1','REMOTE_TOKEN':'secret2'}); r={x.server_id:x for x in routes}
        self.assertTrue(r['local'].permits('new_tool')); self.assertFalse(r['remote'].permits('write')); self.assertTrue(r['remote'].permits('read')); self.assertTrue(caps['local'].all_resources); self.assertIn('local',pools); self.assertEqual(r['local'].timeout,500)
        self.assertEqual(dict(r['remote'].connect.headers)['Authorization'],'Bearer secret2'); self.assertNotIn('secret2',repr(r['remote'])); self.assertNotIn('secret1',(self.state/'approved.json').read_text())
    def test_missing_env_no_fallback(self):
        self.ok()
        with self.assertRaises(ConfigError): build_routes(self.cfg,self.state,env={})
    def test_only_approved_route_resolves(self):
        self.ok(); routes,_,_=build_routes(self.cfg,self.state,only='local',env={'DEMO_TOKEN':'x'}); self.assertEqual(len(routes),1)
        with self.assertRaises(ConfigError): build_routes(self.cfg,self.state,only='unknown',env={})
    def test_literal_header_rejected(self):
        self.data['mcpServers']['remote']['headers']['Authorization']='secret'; self.write()
        with self.assertRaises(ConfigError): preview(self.cfg)
    def test_duplicate_json_key(self):
        self.cfg.write_text('{"mcpServers":{},"mcpServers":{}}')
        with self.assertRaises(ConfigError): preview(self.cfg)
    def test_unknown_config_field(self):
        self.data['mcpServers']['local']['unexpected']=True; self.write()
        with self.assertRaises(ConfigError): preview(self.cfg)
    def test_relative_executable_preview_but_not_approve(self):
        self.data['mcpServers']['local']['command']='python'; self.write(); self.assertFalse(preview(self.cfg).summary()['servers'][0]['absolute_executable'])
        with self.assertRaises(ConfigError): self.ok()
    def test_remote_insecure_url(self):
        self.data['mcpServers']['remote']['url']='http://example.invalid/mcp'; self.write()
        with self.assertRaises(ValueError): preview(self.cfg)
    def test_policy_wrong_types(self):
        self.pol.write_text(json.dumps({'servers':{'local':{'all_tools':1}}}))
        with self.assertRaises(ConfigError): self.ok()
    def test_dashboard_no_secrets_no_network(self):
        self.ok(); h=dashboard(status(self.cfg,self.state)); self.assertIn('Content-Security-Policy',h); self.assertIn('Approved',h); self.assertNotIn('example.invalid',h); self.assertNotIn('DEMO_TOKEN',h); self.assertNotIn('<script',h)
        data={'servers':[{'id':'<script>alert(1)</script>','transport':'stdio','approved':False,'pool':False}]}; self.assertIn('&lt;script&gt;',dashboard(data))
    def test_invalid_receipt_policy_denied(self):
        self.ok(); f=self.state/'approved.json'; r=json.loads(f.read_text()); r['servers']['local']['all_tools']='true'; f.write_text(json.dumps(r))
        with self.assertRaises(ConfigError): build_routes(self.cfg,self.state,env={})
    def test_probe_only_discovery(self):
        self.ok(); events=[]
        class Session:
            async def list_tools(self): events.append('list'); return {'tools':[{'name':'x'}],'nextCursor':'next'}
            async def call_tool(self,*a): raise AssertionError('not allowed')
        @asynccontextmanager
        async def connect(): events.append('connect'); yield Session()
        from universal_router import ServerRoute
        with patch('mcp_manager.build_routes',return_value=([ServerRoute('local',connect)],{},{})):
            r=asyncio.run(probe(self.cfg,self.state,'local'))
        self.assertEqual(events,['connect','list']); self.assertTrue(r['more_pages']); self.assertFalse(r['tools_called'])
    def test_oversized_config(self):
        self.cfg.write_bytes(b' '* (1024*1024+1))
        with self.assertRaises(ConfigError): preview(self.cfg)
