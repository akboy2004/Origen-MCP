import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from connectivity import plan, write_named_config, origin, hostname, main

class ConnectivityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve(); self.root.chmod(0o700)
        self.cf=self.root/('cloudflared.exe' if os.name=='nt' else 'cloudflared')
        self.ts=self.root/('tailscale.exe' if os.name=='nt' else 'tailscale')
        for p in (self.cf,self.ts): p.write_bytes(b'fixture not real executable'); p.chmod(0o700)
        self.cred=self.root/'credential.json'; self.cred.write_text('{"TunnelSecret":"test-only-not-real"}'); self.cred.chmod(0o600)
        self.dest=self.root/'tunnel.yml'
        self.kw={'host':'mcp.example.com','tunnel_id':'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee','credentials':self.cred,'config':self.dest}
    def named(self,**kw): return plan('cloudflare-named',self.cf,**(self.kw|kw))
    def test_named_config(self):
        p=self.named(); self.assertFalse(self.dest.exists()); self.assertEqual(p['config']['ingress'],[{'hostname':'mcp.example.com','service':'http://127.0.0.1:8767'},{'service':'http_status:404'}]); self.assertFalse(p['activated'])
    def test_write_and_no_overwrite(self):
        p=self.named(); write_named_config(p); self.assertEqual(json.loads(self.dest.read_text()),p['config']); self.assertNotIn('test-only-not-real',self.dest.read_text())
        with self.assertRaises(ValueError): write_named_config(p)
    def test_modes(self):
        for mode,binary,public,expected in [('cloudflare-quick',self.cf,True,'--url'),('tailscale-serve',self.ts,False,'serve'),('tailscale-funnel',self.ts,True,'funnel')]:
            p=plan(mode,binary); self.assertEqual(p['public'],public); self.assertIn(expected,p['launch_argv']); self.assertFalse(p['public_release_approved']); self.assertFalse(p['activated'])
    def test_no_shell_or_launch(self):
        with patch('subprocess.Popen',side_effect=AssertionError('should never spawn')), patch('subprocess.run',side_effect=AssertionError('should never spawn')):
            write_named_config(self.named()); plan('tailscale-serve',self.ts)
    def test_invalid_port(self):
        for v in [True,0,65536,'8767',8767.0]:
            with self.subTest(v=v),self.assertRaises(ValueError): origin(v)
    def test_host_injection(self):
        for v in ['*.example.com','http://example.com','example.com:443','example.com\nfoo','example.com/a','127.0.0.1','a.local','EXAMPLE.COM','a..com','a-.com']:
            with self.subTest(v=v),self.assertRaises(ValueError): hostname(v)
    def test_wrong_binary(self):
        with self.assertRaises(ValueError): plan('cloudflare-quick',self.ts)
    def test_named_options_rejected_elsewhere(self):
        with self.assertRaises(ValueError): plan('tailscale-serve',self.ts,host='mcp.example.com')
    def test_wrong_uuid(self):
        with self.assertRaises(ValueError): self.named(tunnel_id='not-id')
    def test_tampered_plan(self):
        p=self.named(); p['config']['ingress'][0]['service']='http://192.168.1.1:22'
        with self.assertRaises(ValueError): write_named_config(p)
        self.assertFalse(self.dest.exists())
    def test_changed_binary(self):
        p=self.named(); self.cf.write_bytes(b'changed')
        with self.assertRaises(ValueError): write_named_config(p)
    @unittest.skipIf(os.name=='nt','Windows ACL needs host verification')
    def test_credential_permissions(self):
        self.cred.chmod(0o644)
        with self.assertRaises(ValueError): self.named()
    @unittest.skipIf(os.name=='nt','Windows ACL needs host verification')
    def test_config_directory_permissions(self):
        self.root.chmod(0o755)
        with self.assertRaises(ValueError): write_named_config(self.named())
    def test_relative_config(self):
        with self.assertRaises(ValueError): self.named(config='config.yml')
    def test_config_symlink(self):
        try: self.dest.symlink_to(self.root/'nonexistent')
        except OSError: self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError): self.named()
    def test_no_secret_in_plan(self):
        self.assertNotIn('test-only-not-real',json.dumps(self.named()))
    def test_invalid_mode(self):
        with self.assertRaises(ValueError): plan('unknown',self.cf)

if __name__=='__main__': unittest.main()
