import errno, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from isolated_python import runtime_manifest
from windows_acceptance import stage_probe, verify_probe
from windows_guest_fixture import checks, read_only_open

class WindowsAcceptanceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name).resolve();self.runtime=self.root/'runtime';self.runtime.mkdir();(self.runtime/'python.exe').write_bytes(b'fake-runtime-for-config-test');self.dest=self.root/'stage';self.digest=runtime_manifest(self.runtime)['sha256']
    def stage(self):return stage_probe(str(self.runtime),str(self.dest),self.digest,confirm='STAGE SYNTHETIC WINDOWS FIXTURE')
    def test_fixed_probe_staging(self):
        r=self.stage();self.assertFalse(r['guest_fixture_executed']);self.assertFalse(r['public_approval']);self.assertTrue(verify_probe(self.dest)['fixed_fixture_verified']);s=(self.dest/'isolated_job.wsb').read_text();self.assertIn('<Networking>Disable</Networking>',s);self.assertEqual(s.count('<ReadOnly>true</ReadOnly>'),2)
    def test_confirmation_required(self):
        with self.assertRaises(ValueError):stage_probe(str(self.runtime),str(self.dest),self.digest,confirm='yes')
        self.assertFalse(self.dest.exists())
    def test_modified_input_denied(self):
        self.stage();(self.dest/'input'/'job.py').write_text('changed')
        with self.assertRaises(ValueError):verify_probe(self.dest)
    def test_unexpected_write_does_not_modify(self):
        p=self.runtime/'python.exe';before=p.read_bytes();self.assertEqual(read_only_open(p),'unexpected_write_access');self.assertEqual(p.read_bytes(),before)
    def test_denied_vs_missing(self):
        with patch('windows_guest_fixture.os.open',side_effect=PermissionError(errno.EACCES,'denied')):self.assertEqual(read_only_open('fake'),'denied')
        self.assertEqual(read_only_open(self.root/'missing'),'error')
    def test_guest_scratch_and_read(self):
        p=self.runtime/'python.exe';r=checks(p,p,self.root);self.assertTrue(r['guest_scratch_write']);self.assertTrue(r['runtime_read']);self.assertEqual(r['runtime_write_open'],'unexpected_write_access')
