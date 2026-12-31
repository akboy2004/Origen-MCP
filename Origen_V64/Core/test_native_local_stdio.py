import json, os, subprocess, sys, tempfile, unittest, zipfile, hashlib
from pathlib import Path
from unittest.mock import patch
from mcp_manager import approve, preview, ConfigError
from native_local_stdio import prepare, launch

class NativeLocalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.cfg=self.root/'config.json'; self.pol=self.root/'policy.json'; self.state=self.root/'state'
        self.data={'mcpServers':{'demo':{'command':sys.executable,'args':['-c','import sys; sys.stdout.buffer.write(sys.stdin.buffer.read()); sys.stdout.buffer.flush()'],'env':{'DEMO':'${env:DEMO}'}}}}
        self.policy={'all_tools':True,'all_resources':True,'all_templates':True,'all_prompts':True}
        self.write()
    def write(self):
        self.cfg.write_text(json.dumps(self.data)); self.pol.write_text(json.dumps({'servers':{'demo':self.policy}}))
        approve(self.cfg,self.pol,self.state,preview(self.cfg).digest)
    def prepare(self,**kwargs):
        return prepare(self.cfg,self.state,'demo',full_local_trust=True,env={'DEMO':'yes','UNRELATED_SECRET':'no','PATH':os.environ.get('PATH','')},**kwargs)
    def test_explicit_trust(self):
        with self.assertRaises(ConfigError): prepare(self.cfg,self.state,'demo')
    def test_restricted_route(self):
        self.policy['all_templates']=False; self.write()
        with self.assertRaises(ConfigError): self.prepare()
    def test_changed_configuration(self):
        self.cfg.write_text(self.cfg.read_text()+' ')
        with self.assertRaises(ConfigError): self.prepare()
    def test_unrelated_credentials_not_inherited(self):
        _,_,env=self.prepare(); self.assertEqual(env['DEMO'],'yes'); self.assertNotIn('UNRELATED_SECRET',env)
    def test_remote_refused(self):
        self.data['mcpServers']['demo']={'type':'streamable-http','url':'https://example.invalid/mcp'}; self.write()
        with self.assertRaises(ConfigError): self.prepare()
    def test_executable_digest_mismatch(self):
        self.data['mcpServers']['demo']['sha256']='0'*64; self.write()
        with self.assertRaises(ValueError): self.prepare()
    def test_failed_approval_never_spawns(self):
        with patch('native_local_stdio.subprocess.Popen') as p:
            with self.assertRaises(ConfigError): launch(self.cfg,self.state,'demo')
            p.assert_not_called()
    def test_actual_subprocess_byte_parity(self):
        # Byte-level transport fixture, not an MCP SDK conformance test.
        messages=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{'sampling':{},'elicitation':{}}}}, {'jsonrpc':'2.0','method':'notifications/progress','params':{'progressToken':'x','progress':3}}, {'jsonrpc':'2.0','id':2,'result':{'content':[{'type':'image','data':'AAEC','mimeType':'image/png'},{'type':'text','text':'नमस्ते'}],'structuredContent':{'a':1}}}, {'jsonrpc':'2.0','id':3,'method':'future/extension','params':{'extra':True}}]
        raw=b''.join((json.dumps(m,ensure_ascii=False)+'\n').encode() for m in messages)+b' '+b'x'*100000+b'\n'
        r=subprocess.run([sys.executable,str(Path(__file__).with_name('native_local_stdio.py')),'--config',str(self.cfg),'--state',str(self.state),'--server','demo','--full-local-trust'],input=raw,capture_output=True,timeout=15,env={**os.environ,'DEMO':'yes'})
        self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(r.stdout,raw); self.assertEqual(r.stderr,b'')
    def test_child_exit_code(self):
        self.data['mcpServers']['demo']['args']=['-c','raise SystemExit(7)']; self.write()
        self.assertEqual(launch(self.cfg,self.state,'demo',full_local_trust=True,env={'DEMO':'yes'}),7)

if __name__=='__main__': unittest.main()
