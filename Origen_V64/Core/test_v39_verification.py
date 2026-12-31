import asyncio,hashlib,tempfile,unittest,zipfile
from pathlib import Path
from verify_distribution import verify
from local_security_benchmark import benchmark
class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)/'x.zip'
    def build(self,name='a.py',contents=b'hello',manifest=None,extra=None):
        with zipfile.ZipFile(self.p,'w') as z:
            z.writestr(name,contents);z.writestr('SHA256SUMS.txt',manifest if manifest is not None else hashlib.sha256(contents).hexdigest()+'  '+name+'\n')
            if extra:z.writestr(*extra)
    def test_valid(self):
        self.build();r=verify(self.p);self.assertEqual(r['files_verified'],1);self.assertFalse(r['external_digest_matched']);self.assertFalse(r['public_release_approved'])
        self.assertTrue(verify(self.p,r['sha256'])['external_digest_matched'])
    def test_external_mismatch(self):
        self.build()
        with self.assertRaises(ValueError):verify(self.p,'0'*64)
    def test_tampered(self):
        self.build(manifest='0'*64+'  a.py\n')
        with self.assertRaises(ValueError):verify(self.p)
    def test_extra_file(self):
        self.build(extra=('hidden.py',b'x'))
        with self.assertRaises(ValueError):verify(self.p)
    def test_traversal(self):
        self.build(name='../a.py')
        with self.assertRaises(ValueError):verify(self.p)
    def test_case_duplicate(self):
        self.build(extra=('A.PY',b'x'))
        with self.assertRaises(ValueError):verify(self.p)
    def test_benchmark(self):
        r=asyncio.run(benchmark(10));self.assertEqual(r['audited_managed']['operations'],10);self.assertGreater(r['audit_records'],10);self.assertFalse(r['public_release_approved'])
    def test_invalid_benchmark(self):
        with self.assertRaises(ValueError):asyncio.run(benchmark(0))
if __name__=='__main__':unittest.main()
