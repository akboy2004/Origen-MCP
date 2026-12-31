import tempfile, unittest, zipfile, hashlib
from pathlib import Path
from unittest.mock import patch, Mock
import regression_acceptance as r
from verify_distribution import verify

class Runner(unittest.TestCase):
    def simulate(self, text, code=0):
        p=Mock();p.communicate.return_value=(text.encode(),None);p.returncode=code
        with patch.object(r.subprocess,'Popen',return_value=p):return r.run_module('test_release_check')
    def test_pass(self):self.assertEqual(self.simulate('Ran 3 tests in 0.012s\n\nOK\n')['status'],'passed')
    def test_skip(self):
        x=self.simulate('Ran 3 tests in 0.012s\n\nOK (skipped=1)\n');self.assertEqual(x['status'],'incomplete');self.assertEqual(x['skipped'],1)
    def test_expected_failure(self):
        x=self.simulate('Ran 3 tests in 0.012s\n\nOK (expected failures=1)\n');self.assertEqual(x['status'],'incomplete');self.assertEqual(x['expected_failures'],1)
    def test_fail(self):self.assertEqual(self.simulate('Ran 3 tests in 0.012s\n\nFAILED (failures=1)\n',1)['status'],'failed')
    def test_zero_or_missing(self):
        for s in ('Ran 0 tests in 0.0s\nOK','OK','secret log'):
            x=self.simulate(s);self.assertEqual(x['status'],'failed');self.assertNotIn('secret log',str(x))
    def test_arbitrary_module_denied(self):
        with self.assertRaises(ValueError):r.run_module('external')
    def test_bad_timeout(self):
        with self.assertRaises(ValueError):r.collect(('test_release_check',),0)
    def test_partial_selection_not_full(self):
        with patch.object(r,'run_module',return_value={'status':'passed','executions':2,'skipped':0}):
            x=r.collect(('test_release_check',));self.assertTrue(x['all_selected_modules_passed']);self.assertFalse(x['full_regression_passed']);self.assertFalse(x['public_release_approved'])
    def test_timeout_and_continue(self):
        p=Mock();p.pid=123;p.communicate.side_effect=[r.subprocess.TimeoutExpired('fixture',5),(b'',None)]
        with patch.object(r.subprocess,'Popen',return_value=p),patch.object(r.os,'killpg',create=True):
            self.assertEqual(r.run_module('test_release_check',5)['status'],'timeout')
        with patch.object(r,'run_module',side_effect=[OSError(),{'status':'passed','executions':2,'skipped':0}]):
            x=r.collect(('test_release_check','test_security'));self.assertFalse(x['all_selected_modules_passed']);self.assertEqual(x['successful_module_executions'],2)

class WindowsArchive(unittest.TestCase):
    def archive(self,names):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.zip'; manifest=''.join(hashlib.sha256(b'x').hexdigest()+'  '+n+'\n' for n in names)
            with zipfile.ZipFile(p,'w') as z:
                for n in names:z.writestr(n,b'x')
                z.writestr('SHA256SUMS.txt',manifest)
            return verify(p)
    def test_invalid_names(self):
        for n in ('CON.txt','folder/AUX.dat','COM¹.txt','x.','x ','a?.py','NUL.tar.gz','CON .txt'):
            with self.subTest(n=n),self.assertRaises(ValueError):self.archive([n])
    def test_collisions(self):
        for names in (['folder','folder/a'],['A/x','a/y'],['é.py','e\u0301.py']):
            with self.subTest(names=names),self.assertRaises(ValueError):self.archive(names)
    def test_valid(self):self.assertEqual(self.archive(['folder/a.py','folder/b.py'])['files_verified'],2)
