import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from project_boundary import ProjectBoundary, Asset, BoundaryDenied
from isolation_fixture_probe import probe,SENTINEL

@unittest.skipUnless(os.name=='posix','POSIX backend')
class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name)/'project'; self.root.mkdir(); (self.root/'sub').mkdir()
        self.data=b'original\x00asset'; self.f=self.root/'sub'/'asset'; self.f.write_bytes(self.data)
        self.digest=hashlib.sha256(self.data).hexdigest()
    def broker(self,path='sub/asset',**kw):
        b=ProjectBoundary(self.root,{'asset':Asset(path,self.digest)},**kw); self.addCleanup(b.close); return b
    def test_native_bytes(self): self.assertEqual(self.broker().read('asset'),self.data)
    def test_unknown(self):
        with self.assertRaises(BoundaryDenied): self.broker().read('../asset')
    def test_bad_paths(self):
        for p in ('../asset','/asset','sub//asset','sub/../asset','C:asset','sub\\asset'):
            with self.subTest(p=p),self.assertRaises(ValueError): self.broker(p)
    def test_symlink(self):
        self.f.unlink(); self.f.symlink_to('/etc/passwd')
        with self.assertRaises(BoundaryDenied): self.broker().read('asset')
    def test_directory_symlink(self):
        (self.root/'link').symlink_to(self.root/'sub',target_is_directory=True)
        with self.assertRaises(BoundaryDenied): self.broker('link/asset').read('asset')
    def test_hardlink(self):
        os.link(self.f,self.root/'alias')
        with self.assertRaises(BoundaryDenied): self.broker().read('asset')
    def test_fifo(self):
        self.f.unlink(); os.mkfifo(self.f)
        with self.assertRaises(BoundaryDenied): self.broker().read('asset')
    def test_changed(self):
        b=self.broker(); self.f.write_bytes(b'different')
        with self.assertRaises(BoundaryDenied): b.read('asset')
    def test_budget(self):
        with self.assertRaises(BoundaryDenied): self.broker(max_bytes=1).read('asset')
    def test_closed(self):
        b=self.broker(); b.close()
        with self.assertRaises(BoundaryDenied): b.read('asset')
    def test_root_symlink(self):
        link=self.root.parent/'link'; link.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(BoundaryDenied): ProjectBoundary(link,{})
    def test_probe_open_protected_fails(self):
        protected=self.root.parent/'protected'; protected.mkdir()
        for p in (self.root,protected): (p/'sentinel.txt').write_bytes(SENTINEL)
        r=probe(self.root,protected); self.assertFalse(r['fixture_pass']); self.assertEqual(r['checks']['protected_read'],'allowed')
        self.assertEqual((protected/'sentinel.txt').read_bytes(),SENTINEL)
    def test_probe_missing_not_denial(self):
        (self.root/'sentinel.txt').write_bytes(SENTINEL)
        r=probe(self.root,self.root.parent/'missing'); self.assertFalse(r['fixture_pass']); self.assertEqual(r['checks']['protected_read'],'error')
    def test_probe_overlap(self):
        with self.assertRaises(ValueError): probe(self.root,self.root/'sub')
