import os, tempfile, unittest, types, json, hashlib
from pathlib import Path
from unittest.mock import patch, Mock
import credential_vault as v
import vault_gateway as vg
from live_dashboard import display_metrics,collect

PW='long-local-passphrase-123'; D='a'*64; E='b'*64
class VaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.p=Path(self.tmp.name)/'secrets.bin'; v.initialize(self.p,PW)
    def tearDown(self): self.tmp.cleanup()
    def store(self): v.set_secret(self.p,PW,D,'blender','TOKEN','test-secret-unmistakable')
    def test_roundtrip_encrypted(self):
        self.store(); self.assertNotIn(b'test-secret-unmistakable',self.p.read_bytes()); self.assertEqual(v.scoped_environment(self.p,PW,D,'blender',['TOKEN']),{'TOKEN':'test-secret-unmistakable'})
    def test_wrong_password(self):
        with self.assertRaises(v.VaultError): v.list_slots(self.p,'wrong-password-123')
    def test_tampered_ciphertext(self):
        b=bytearray(self.p.read_bytes()); b[-1]^=1; self.p.write_bytes(b)
        with self.assertRaises(v.VaultError): v.list_slots(self.p,PW)
    def test_no_overwrite(self):
        before=self.p.read_bytes()
        with self.assertRaises(v.VaultError): v.initialize(self.p,PW)
        self.assertEqual(before,self.p.read_bytes())
    def test_cross_server_denied(self):
        self.store()
        with self.assertRaises(v.VaultError): v.scoped_environment(self.p,PW,D,'unity',['TOKEN'])
    def test_config_change_denied(self):
        self.store()
        with self.assertRaises(v.VaultError): v.scoped_environment(self.p,PW,E,'blender',['TOKEN'])
    def test_metadata_no_secret(self):
        self.store(); self.assertEqual(v.list_slots(self.p,PW),[{'config_sha256':D,'server':'blender','name':'TOKEN'}])
    def test_delete(self):
        self.store(); v.remove_secret(self.p,PW,D,'blender','TOKEN'); self.assertEqual(v.list_slots(self.p,PW),[])
    def test_bad_secret_no_mutation(self):
        before=self.p.read_bytes()
        with self.assertRaises(v.VaultError): v.set_secret(self.p,PW,D,'blender','TOKEN','bad\nheader')
        self.assertEqual(before,self.p.read_bytes())
    def test_randomized_ciphertext(self):
        self.store(); first=self.p.read_bytes(); self.store(); self.assertNotEqual(first,self.p.read_bytes())
    @unittest.skipIf(os.name=='nt','POSIX mode test')
    def test_world_readable_rejected(self):
        self.p.chmod(0o644)
        with self.assertRaises(v.VaultError): v.list_slots(self.p,PW)
    @unittest.skipIf(os.name=='nt','POSIX symlink test')
    def test_symlink_rejected(self):
        link=self.p.with_name('link'); link.symlink_to(self.p)
        with self.assertRaises(v.VaultError): v.list_slots(link,PW)
    def test_missing_crypto_fails_closed(self):
        with patch.object(v,'_crypto',side_effect=v.VaultError('missing')):
            with self.assertRaises(v.VaultError): v.list_slots(self.p,PW)
class IntegrationTests(unittest.TestCase):
    def test_only_approved_scope_passed(self):
        p=types.SimpleNamespace(digest=D,servers={'a':{'env':{'API':'${env:KEY}'},'headers':{'Authorization':'Bearer ${env:SECOND}'}}})
        with patch.object(vg,'preview',return_value=p),patch.object(vg,'read_json',return_value=({},E)),patch.object(vg,'receipt'),patch.object(vg,'validate_receipt',return_value={'a':{}}),patch.object(vg,'scoped_environment',return_value={'KEY':'secret','SECOND':'other'}) as scope,patch.object(vg.IntegratedGateway,'from_reviewed_config',return_value='runtime') as factory:
            self.assertEqual(vg.open_gateway('security','config','state','a','vault',PW),'runtime'); scope.assert_called_once_with('vault',PW,D,'a',{'KEY','SECOND'}); self.assertEqual(factory.call_args.kwargs,{'only':'a','env':{'KEY':'secret','SECOND':'other'}})
    def test_unapproved_never_unlocks(self):
        with patch.object(vg,'preview'),patch.object(vg,'read_json',return_value=({},E)),patch.object(vg,'receipt'),patch.object(vg,'validate_receipt',return_value={}),patch.object(vg,'scoped_environment') as scope:
            with self.assertRaises(vg.ConfigError): vg.open_gateway('security','config','state','a','vault',PW)
            scope.assert_not_called()
    def test_changed_config_no_factory(self):
        p=types.SimpleNamespace(digest=D,servers={'a':{'env':{'API':'${env:KEY}'}}}); q=types.SimpleNamespace(digest=E)
        with patch.object(vg,'preview',side_effect=[p,q]),patch.object(vg,'read_json',return_value=({},E)),patch.object(vg,'receipt'),patch.object(vg,'validate_receipt',return_value={'a':{}}),patch.object(vg,'scoped_environment',return_value={'KEY':'secret'}),patch.object(vg.IntegratedGateway,'from_reviewed_config') as factory:
            with self.assertRaises(vg.ConfigError): vg.open_gateway('security','config','state','a','vault',PW)
            factory.assert_not_called()
class DashboardTests(unittest.TestCase):
    def test_unavailable_not_zero(self): self.assertEqual(display_metrics({})['CPU'],'Unavailable')
    def test_ram_and_network(self):
        d=display_metrics({'cpu_percent':20,'ram_used_bytes':2**30,'ram_total_bytes':2**31,'network_sent_bytes':2**20,'network_received_bytes':3*2**20}); self.assertEqual(d['RAM'],'1.0 / 2.0 GiB'); self.assertIn('3.0 MiB',d['Network totals'])
    def test_no_secret_in_config_summary(self):
        a=types.SimpleNamespace(gpu=None,status=None,config='config',state='state')
        with patch('live_dashboard.snapshot',return_value={}),patch('live_dashboard.status',return_value={'servers':[{'id':'a','transport':'stdio','approved':True,'pool':True,'token':'secret'}]}):
            _,r=collect(a); self.assertEqual(r,[('a','stdio','Approved','On')]); self.assertNotIn('secret',str(r))
    def test_invalid_sample(self): self.assertEqual(display_metrics({'cpu_percent':float('nan')})['CPU'],'Unavailable')
if __name__=='__main__': unittest.main()
