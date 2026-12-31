"""V60 offline acceptance. Only synthetic identities and mock transports."""
from pathlib import Path
import unittest, time, httpx
from unittest.mock import patch
import dependency60, regression_acceptance, owner56, test_oauth_access_verifier
from oauth_fields60 import scope_set, reviewed_https
from oauth_introspection import IntrospectionVerifier
from oauth_access_verifier import JWTAccessVerifier
from universal_router import RouteDenied

class Local(unittest.TestCase):
    def test_every_bundled_python_test_is_selected(self):
        self.assertEqual(set(regression_acceptance.MODULES),{p.stem for p in Path(__file__).parent.glob('test*.py')})

    def test_new_unreviewed_test_invalidates_full_suite(self):
        with patch.object(regression_acceptance,'ROOT') as root,patch.object(regression_acceptance,'run_module',return_value=dict(status='passed',executions=1,skipped=0)):
            root.glob.return_value=[Path('test_new.py')]
            r=regression_acceptance.collect()
            self.assertFalse(r['full_regression_passed'])
            self.assertEqual(r['unlisted_modules'],['test_new'])

    def test_owner_environment_versions(self):
        good={'mcp':'2.4.1','PyJWT':'2.14.0','fastmcp':'4.2.9','fastmcp-slim':'4.2.9','starlette':'1.6.0'}
        self.assertTrue(all(dependency60.checks(good.get).values()))
        for name,version in [('mcp','1.29.0'),('mcp','1.30.0'),('mcp','2.4.1rc1'),('mcp','2.5.0'),('mcp','2.0.0'),('PyJWT','2.13.0'),('PyJWT','2.14.0rc1'),('fastmcp',None),('fastmcp-slim','4.2.8'),('starlette','1.1.0')]:
            with self.subTest(name=name,version=version):
                self.assertFalse(all(dependency60.checks({**good,name:version}.get).values()))

    def test_no_truthy_strings_at_readiness_boundary(self):
        env={'ORIGEN_PUBLIC_URL':'https://owner.example.org'}
        a=lambda *a,**kw:dict(status=401,anonymous_denied='false')
        d=lambda *a:dict(metadata_gate_passed='no')
        r=owner56.evaluate({},env,probe=True,anonymous=a,discovery=d)
        self.assertIn('anonymous_access_not_confirmed_blocked',r['missing'])
        r=owner56.evaluate({},env,probe=True,anonymous=lambda *a,**kw:dict(anonymous_denied=True),discovery=d)
        self.assertIn('oauth_metadata_mismatch_or_missing',r['missing'])

    def test_strict_scopes(self):
        self.assertEqual(scope_set('read:a write-b'),{'read:a','write-b'})
        self.assertEqual(scope_set(''),set())
        for value in ['read  write',' read','read\nwrite','a\\b','a"b','read\u00a0write',12]:
            with self.assertRaises(ValueError):scope_set(value)

    def test_reviewed_url(self):
        self.assertEqual(reviewed_https('https://id.example:8443/login'),'https://id.example:8443/login')
        for value in ['http://id','https://','https://@dev','https://a\\b','https://id:70000','https://id:0','https://id\t','https://id?','https://id#']:
            with self.assertRaises(ValueError):reviewed_https(value)

class Access(unittest.IsolatedAsyncioTestCase):
    setUpClass=classmethod(test_oauth_access_verifier.TestJWT.setUpClass.__func__)
    setUp=test_oauth_access_verifier.TestJWT.setUp
    token=test_oauth_access_verifier.TestJWT.token

    def test_explicit_policy_type(self):
        for mode in (0,1,None,'false'):
            with self.assertRaises(ValueError):JWTAccessVerifier('https://issuer.example','resource',{'one':self.pem},require_active=mode)

    async def test_jwt_scope_boundary(self):
        for s in ('read\twrite','read\u2007write'):
            with self.assertRaises(RouteDenied):await self.v.verify(self.token({'scope':s}))

    async def test_introspection_scope_boundary(self):
        data=dict(active=True,iss='https://issuer.example',sub='owner',client_id='app',aud='resource',token_type='Bearer',scope='read\twrite',exp=time.time()+600)
        v=IntrospectionVerifier(issuer=data['iss'],audience='resource',endpoint=data['iss']+'/check',client_id='app',client_secret='fixture',access_only_reviewed=True,transport=httpx.MockTransport(lambda req:httpx.Response(200,json=data)))
        with self.assertRaises(RouteDenied):await v.verify('fixture')
        data['scope']='read write'
        self.assertEqual((await v.verify('fixture')).scopes,{'read','write'})

class DesktopArchive(unittest.TestCase):
    def test_two_level_packages(self):
        import tempfile, zipfile, hashlib
        from verify_distribution import verify
        sha=lambda b:hashlib.sha256(b).hexdigest()
        inner=(sha(b'test')+'  example.py\n').encode()
        outer=(sha(inner)+'  Core/SHA256SUMS.txt\n').encode()
        with tempfile.TemporaryDirectory() as tmp:
            for data,extra,manifest,ok in [(b'test',False,outer,True),(b'changed',False,outer,False),(b'test',True,outer,False),(b'test',False,b'',False)]:
                file=Path(tmp)/'sample.zip'
                with zipfile.ZipFile(file,'w') as z:
                    z.writestr('Origen_V60/SHA256SUMS.txt',manifest)
                    z.writestr('Origen_V60/Core/SHA256SUMS.txt',inner)
                    z.writestr('Origen_V60/Core/example.py',data)
                    if extra:z.writestr('Origen_V60/extra',b'other')
                if ok:self.assertEqual(verify(file)['files_verified'],2)
                else:
                    with self.assertRaises(ValueError):verify(file)

class MeshReview(unittest.TestCase):
    def test_lod_facts_and_warnings(self):
        import test_v56
        from unittest.mock import MagicMock
        helper=test_v56.load_script('metahuman_check56',MagicMock())
        data=helper.assess([100,75,50],2)
        self.assertEqual(data['retained_percent'],[100,75,50])
        self.assertEqual(data['review_notes'],[])
        self.assertEqual(len(helper.assess([100,100,120],0)['review_notes']),3)
        for invalid in ([],[True],[0],[100,-1],[1.5]):
            with self.assertRaises(ValueError):helper.assess(invalid,1)
