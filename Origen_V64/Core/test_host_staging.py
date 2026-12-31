import tempfile, unittest, zipfile
from pathlib import Path
from host_staging import BASE,SUPPORT,prepare,compare_contracts
HERE=Path(__file__).resolve().parent
class StagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'working'; self.root.mkdir()
        for n in BASE: (self.root/n).write_text('# local source\n')
        with zipfile.ZipFile(HERE/'rollback'/'Origen_Personal_Server_Free.zip') as z: self.original=z.read('professional_server.py')
        (self.root/'professional_server.py').write_bytes(self.original)
        self.dest=Path(self.tmp.name)/'stage'
    def test_original_contract_parity(self):
        r=compare_contracts(self.original,(HERE/'professional_server.py').read_bytes());self.assertEqual(len(r['baseline_tools']),4);self.assertFalse(r['missing_tools'] or r['changed_signatures'])
    def test_stage_preserves_working_and_does_not_copy_env(self):
        (self.root/'.env').write_text('test secret');r=prepare(self.root,self.dest,HERE); self.assertTrue(r['original_unchanged_at_check']);self.assertEqual((self.root/'professional_server.py').read_bytes(),self.original);self.assertEqual((self.dest/'baseline'/'professional_server.py').read_bytes(),self.original);self.assertEqual((self.dest/'candidate'/'professional_server.py').read_bytes(),(HERE/'professional_server.py').read_bytes());self.assertFalse((self.dest/'baseline'/'.env').exists());self.assertFalse(r['public_release_approved'])
    def test_existing_destination_refused(self):
        self.dest.mkdir();(self.dest/'marker').write_text('preserve');self.assertRaises(ValueError,prepare,self.root,self.dest,HERE);self.assertEqual((self.dest/'marker').read_text(),'preserve')
    def test_inside_source_refused(self): self.assertRaises(ValueError,prepare,self.root,self.root/'new',HERE)
    def test_missing_source_refused(self):
        (self.root/'server.py').unlink();self.assertRaises(OSError,prepare,self.root,self.dest,HERE);self.assertFalse(self.dest.exists())
    def test_changed_signature_refused(self):
        (self.root/'professional_server.py').write_bytes(self.original.replace(b'limit: int = 60',b'limit: int = 61'));r=prepare(self.root,self.dest,HERE);self.assertFalse(r['staged']);self.assertFalse(self.dest.exists())
    def test_symlink_refused(self):
        target=self.root/'server.py'; target.unlink()
        try: target.symlink_to(self.root/'model_server.py')
        except OSError: self.skipTest('symlink unavailable')
        self.assertRaises(ValueError,prepare,self.root,self.dest,HERE)
    def test_baseline_support_preserved(self):
        (self.root/SUPPORT[0]).write_text('# custom support');prepare(self.root,self.dest,HERE);self.assertEqual((self.dest/'baseline'/SUPPORT[0]).read_text(),'# custom support');self.assertEqual((self.root/SUPPORT[0]).read_text(),'# custom support')
if __name__=='__main__': unittest.main()
