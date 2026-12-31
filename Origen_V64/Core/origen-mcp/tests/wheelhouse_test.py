import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPT=Path(__file__).resolve().parents[1]/'scripts'/'wheelhouse.py'

def sha(b): return hashlib.sha256(b).hexdigest()

def make_wheel(root,name,version,requires=(),extra=None,record_bad=False):
    dist=name.replace('-','_')+'-'+version+'.dist-info'
    files={name.replace('-','_')+'/__init__.py':b'raise RuntimeError("must not be imported during install")\n',dist+'/METADATA':('Metadata-Version: 2.1\nName: '+name+'\nVersion: '+version+'\n'+''.join('Requires-Dist: '+r+'\n' for r in requires)+'\n').encode(),dist+'/WHEEL':b'Wheel-Version: 1.0\nGenerator: origen-test\nRoot-Is-Purelib: true\nTag: py3-none-any\n'}
    files.update(extra or {})
    record=io.StringIO(newline='');w=csv.writer(record)
    for p,b in files.items(): w.writerow([p,'sha256='+base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip('='),str(len(b))])
    w.writerow([dist+'/RECORD','',''])
    if record_bad:w.writerow(['../../outside','',''])
    files[dist+'/RECORD']=record.getvalue().encode()
    filename=name.replace('-','_')+'-'+version+'-py3-none-any.whl'
    target=root/filename
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p,b in files.items():z.writestr(p,b)
    return {'name':name,'version':version,'file':filename,'sha256':sha(target.read_bytes())}

class WheelhouseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.m=self.root/'manifest.json'
    def save(self,wheels):self.m.write_text(json.dumps({'version':1,'wheels':wheels}));return self.m
    def run_cli(self,*args):return subprocess.run([sys.executable,'-I',str(SCRIPT),*map(str,args)],capture_output=True,text=True,timeout=40)
    def test_real_offline_pip_dependency_install(self):
        a=make_wheel(self.root,'origen-fixture','1.0.0',['origen-value>=1.0.0']);b=make_wheel(self.root,'origen-value','1.2.0');self.save([a,b]);r=self.run_cli('inspect',self.m);self.assertEqual(r.returncode,0,r.stderr);d=json.loads(r.stdout)['reviewDigest'];out=self.root/'install';r=self.run_cli('install',self.m,out,d,'--reviewed');self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)['status'],'installed');self.assertTrue((out/'origen_value'/'__init__.py').is_file());self.assertTrue((out/'origen_fixture'/'__init__.py').is_file());self.assertNotEqual(self.run_cli('install',self.m,out,d,'--reviewed').returncode,0)
    def test_modified_wheel(self):
        a=make_wheel(self.root,'sample','1.0.0');self.save([a]);(self.root/a['file']).write_bytes(b'changed');r=self.run_cli('inspect',self.m);self.assertNotEqual(r.returncode,0);self.assertIn('checksum',r.stderr)
    def test_forbidden_startup_hooks_and_traversal(self):
        for key in ('start.pth','../escape.py','sitecustomize.py','payload.dll'):
            a=make_wheel(self.root,'sample','1.0.0',extra={key:b'bad'});self.save([a]);self.assertNotEqual(self.run_cli('inspect',self.m).returncode,0,key)
    def test_bad_record(self):
        a=make_wheel(self.root,'sample','1.0.0',record_bad=True);self.save([a]);r=self.run_cli('inspect',self.m);self.assertNotEqual(r.returncode,0);self.assertIn('RECORD',r.stderr)
    def test_external_dependency_or_missing_wheel(self):
        for dep in ('evil @ https://example.invalid/x.whl','missing>=1.0.0','x; python_version < "3.0"'):
            a=make_wheel(self.root,'sample','1.0.0',[dep]);self.save([a]);self.assertNotEqual(self.run_cli('inspect',self.m).returncode,0)
    def test_review_digest_and_failure_cleanup(self):
        a=make_wheel(self.root,'sample','1.0.0',['value>=2.0.0']);b=make_wheel(self.root,'value','1.0.0');self.save([a,b]);r=self.run_cli('inspect',self.m);self.assertEqual(r.returncode,0,r.stderr);d=json.loads(r.stdout)['reviewDigest'];out=self.root/'install';r=self.run_cli('install',self.m,out,'0'*64,'--reviewed');self.assertNotEqual(r.returncode,0);self.assertFalse(out.exists());r=self.run_cli('install',self.m,out,d,'--reviewed');self.assertNotEqual(r.returncode,0);self.assertFalse(out.exists())
    def test_cross_wheel_collision(self):
        a=make_wheel(self.root,'sample','1.0.0',extra={'common.py':b'a'});b=make_wheel(self.root,'value','1.0.0',extra={'common.py':b'b'});self.save([a,b]);r=self.run_cli('inspect',self.m);self.assertNotEqual(r.returncode,0);self.assertIn('collision',r.stderr)

if __name__=='__main__':unittest.main(verbosity=2)
