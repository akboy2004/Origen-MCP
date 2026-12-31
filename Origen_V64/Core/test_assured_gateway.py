import tempfile,time,unittest
from pathlib import Path
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from auth_assurance import AssurancePolicy
from assured_gateway import AssuredManagedSecurity
from oauth_access_verifier import JWTAccessVerifier
from persistent_audit import AuditJournal
from managed_enrollment import EnrollmentRegistry
from gateway_security import Grant, VerifiedAccess
from unified_host import UnifiedHost
from integrated_gateway import IntegratedGateway
from universal_router import ServerRoute,RouteDenied
from test_auth_assurance import ISS,AUD,ID,claims,policy
from test_capability_router import RichFixture

class Tests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        cls.pem=cls.key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo)
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);p=Path(self.tmp.name)
        self.r=EnrollmentRegistry(p/'registry.db',create=True);self.addCleanup(self.r.close)
        self.j=AuditJournal(p/'audit.db',b'x'*32,create=True);self.addCleanup(self.j.close)
        self.active=True
        async def active(t):return self.active
        self.provider=JWTAccessVerifier(ISS,AUD,{'key':self.pem},active_check=active,assurance_policy=policy())
        self.grants={ID:(Grant('a','discover'),Grant('a','connect'),Grant('a','call',keys=frozenset({'look'})))}
        self.s=AssuredManagedSecurity(ISS,AUD,self.grants,provider_verifier=self.provider,registry=self.r,journal=self.j)
        self.s.register_local(ID,consent_ref='fixture',expires_at=time.time()+600);self.s.approve_local(ID);self.s.resume()
        self.f=RichFixture();self.host=UnifiedHost(IntegratedGateway(self.s,[ServerRoute('a',self.f.connect,tools=frozenset({'look'}))],{},{}));self.addAsyncCleanup(self.host.close)
    def token(self,**patch):return jwt.encode(claims(**patch),self.key,algorithm='RS256',headers={'typ':'at+jwt','kid':'key'})
    async def call(self,verify):return await self.host.dispatch(verify,'tools/call',{'server_id':'a','name':'look'})
    async def test_native(self):
        self.assertIs(await self.call(self.s.bind_token(self.token())),self.f.result)
        self.assertEqual(self.j.verify(),self.j.checkpoint())
    async def test_no_plain_callback(self):
        async def forged():return VerifiedAccess(*ID,frozenset({AUD}),frozenset({'read'}),time.time()+300,'forged')
        with self.assertRaises(RouteDenied):await self.call(forged)
        with self.assertRaises(RouteDenied):await self.call(self.provider.bind(self.token()))
        self.assertEqual(self.f.opened,0)
    async def test_invalid_assurance_no_connect(self):
        with self.assertRaises(RouteDenied):await self.call(self.s.bind_token(self.token(acr='weak')))
        self.assertEqual(self.f.opened,0)
    async def test_provider_policy_removed(self):
        b=self.s.bind_token(self.token());self.provider.assurance_policy=None
        with self.assertRaises(RouteDenied):await self.call(b)
        self.assertEqual(self.f.opened,0)
    async def test_revocation_during_call(self):
        async def call(*a,**kw):self.active=False;return self.f.result
        self.f.call_tool=call
        with self.assertRaises(RouteDenied):await self.call(self.s.bind_token(self.token()))
    async def test_local_revoke(self):
        b=self.s.bind_token(self.token());self.s.revoke_identity(ID)
        with self.assertRaises(RouteDenied):await self.call(b)
        self.assertEqual(self.f.opened,0)
    async def test_paused(self):
        self.s.pause()
        with self.assertRaises(RouteDenied):await self.call(self.s.bind_token(self.token()))
        self.assertEqual(self.f.opened,0)
    def test_bad_binding(self):
        for t in (None,'','bad token','a'*32769,'\n','न'):
            with self.subTest(t=type(t)),self.assertRaises(RouteDenied):self.s.bind_token(t)
        token=self.token();self.assertNotIn(token,repr(self.s.bind_token(token)))
    def test_unassured_provider(self):
        self.provider.assurance_policy=None
        with self.assertRaises(ValueError):AssuredManagedSecurity(ISS,AUD,self.grants,provider_verifier=self.provider,registry=self.r,journal=self.j)
