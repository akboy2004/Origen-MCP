import time,unittest,jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from oauth_access_verifier import JWTAccessVerifier,RouteDenied
class TestJWT(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048);cls.other=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        cls.pem=cls.key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo)
    def setUp(self):
        self.active=True
        async def check(t):return self.active
        self.v=JWTAccessVerifier('https://issuer.example','https://mcp.example/mcp',{'one':self.pem},active_check=check)
    def token(self,patch=None,header=None,key=None):
        c={'iss':'https://issuer.example','aud':'https://mcp.example/mcp','sub':'owner','client_id':'client','iat':int(time.time()),'exp':int(time.time()+120),'jti':'one','scope':'read write'};c.update(patch or {})
        return jwt.encode(c,key or self.key,algorithm='RS256',headers={'typ':'at+jwt','kid':'one',**(header or {})})
    async def test_valid(self):
        a=await self.v.verify(self.token());self.assertEqual(a.subject,'owner');self.assertEqual(a.scopes,{'read','write'})
    async def test_invalid(self):
        for patch in ({'aud':'wrong'},{'iss':'https://wrong.example'},{'exp':1},{'iat':int(time.time()+200)},{'nbf':int(time.time()+200)},{'sub':''},{'scope':['read']},{'cnf':{'jkt':'x'}},{'cnf':None},{'exp':True}):
            with self.subTest(patch=patch),self.assertRaises(RouteDenied):await self.v.verify(self.token(patch))
    async def test_signature(self):
        with self.assertRaises(RouteDenied):await self.v.verify(self.token(key=self.other))
    async def test_header(self):
        for h in ({'typ':'JWT'},{'kid':'unknown'},{'jku':'https://evil.example'},{'crit':['x']}):
            with self.subTest(h=h),self.assertRaises(RouteDenied):await self.v.verify(self.token(header=h))
    async def test_revocation(self):
        v=self.v.bind(self.token());await v();self.active=False
        with self.assertRaises(RouteDenied):await v()
    async def test_config(self):
        with self.assertRaises(ValueError):JWTAccessVerifier('https://issuer.example','aud',{'one':self.pem})
    async def test_malformed(self):
        for t in ('x','a'*33000,None):
            with self.assertRaises(RouteDenied):await self.v.verify(t)
