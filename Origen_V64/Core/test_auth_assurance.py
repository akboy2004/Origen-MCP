import time, unittest, tempfile, json
from pathlib import Path
from unittest.mock import patch
import jwt, httpx
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from auth_assurance import AssurancePolicy
from oauth_access_verifier import JWTAccessVerifier
from oauth_introspection import IntrospectionVerifier
from gateway_security import Grant
from managed_enrollment import EnrollmentRegistry, ManagedEnrollmentSecurity
from universal_router import RouteDenied

ISS='https://issuer.example'; AUD='https://mcp.example/mcp'; ACR='urn:fixture:reviewed-passkey'; ID=(ISS,'owner','client')

def policy(**patches):
    args=dict(issuer=ISS,audience=AUD,accepted_acr=frozenset({ACR}),max_age_seconds=60,required_amr=frozenset({'fixture-hardware'}),provider_mapping_reviewed=True)
    args.update(patches);return AssurancePolicy(**args)

def claims(**patches):
    now=int(time.time()); c=dict(iss=ISS,aud=AUD,sub='owner',client_id='client',iat=now,exp=now+300,jti='fixture',scope='read',acr=ACR,auth_time=now-5,amr=['fixture-hardware'])
    c.update(patches); return c

class JWTTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        cls.pem=cls.key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo)
    def setUp(self):
        self.active=True
        async def active(t): return self.active
        self.active_check=active
        self.v=JWTAccessVerifier(ISS,AUD,{'key':self.pem},active_check=active,assurance_policy=policy())
    def token(self,c=None,typ='at+jwt',key=None):
        return jwt.encode(claims() if c is None else c,key or self.key,algorithm='RS256',headers={'kid':'key','typ':typ})
    async def test_valid_and_capped(self):
        c=claims(); a=await self.v.verify(self.token(c));self.assertEqual(a.identity,ID); self.assertEqual(a.expires_at,c['auth_time']+60);self.assertEqual(a.scopes,{'read'})
    async def test_wrong_acr_or_method(self):
        for c in [claims(acr='mfa'),claims(acr=['mfa']),claims(amr=[]),claims(amr='fixture-hardware'),claims(amr=[1])]:
            with self.subTest(c=c),self.assertRaises(RouteDenied):await self.v.verify(self.token(c))
    async def test_missing_claims(self):
        for key in ('acr','auth_time','amr','iat'):
            c=claims(); del c[key]
            with self.subTest(key=key),self.assertRaises(RouteDenied):await self.v.verify(self.token(c))
    async def test_stale_refresh_fails(self):
        with self.assertRaises(RouteDenied): await self.v.verify(self.token(claims(auth_time=int(time.time())-61)))
    async def test_invalid_time(self):
        for x in (True,'123',-1,time.time()+200,float('nan')):
            with self.subTest(x=x),self.assertRaises(RouteDenied):await self.v.verify(self.token(claims(auth_time=x)))
    async def test_auth_after_issue(self):
        with self.assertRaises(RouteDenied):await self.v.verify(self.token(claims(iat=int(time.time())-10,auth_time=int(time.time())-2)))
    async def test_signature_and_token_type(self):
        for token in (self.token(typ='JWT'),self.token(key=rsa.generate_private_key(public_exponent=65537,key_size=2048))):
            with self.assertRaises(RouteDenied):await self.v.verify(token)
    async def test_active_recheck(self):
        v=self.v.bind(self.token());await v();self.active=False
        with self.assertRaises(RouteDenied):await v()
    async def test_managed_integration(self):
        with tempfile.TemporaryDirectory() as d:
            r=EnrollmentRegistry(Path(d)/'r.db',create=True)
            try:
                r.register_pending(ID,consent_ref='fixture',expires_at=time.time()+600);r.approve(ID)
                s=ManagedEnrollmentSecurity(ISS,AUD,{ID:(Grant('a','discover'),)},registry=r,start_paused=False)
                async with s.request(self.v.bind(self.token())) as h:
                    self.assertTrue(await s.authorize(h,'a','discover'))
                    s.revoke_identity(ID)
                    self.assertFalse(await s.authorize(h,'a','discover'))
                with self.assertRaises(RouteDenied):
                    async with s.request(self.v.bind(self.token())): pass
            finally:r.close()
    def test_config_rejects_unreviewed(self):
        for p in ({'provider_mapping_reviewed':False},{'accepted_acr':frozenset()},{'max_age_seconds':True},{'max_age_seconds':0}):
            with self.subTest(p=p),self.assertRaises(ValueError):policy(**p)
        with self.assertRaises(ValueError):JWTAccessVerifier(ISS,AUD,{'key':self.pem},require_active=False,assurance_policy=policy())
        with self.assertRaises(ValueError):JWTAccessVerifier(ISS,AUD,{'key':self.pem},active_check=self.active_check,assurance_policy=policy(audience='other'))

class IntrospectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data=claims(active=True,token_type='Bearer')
        async def handle(req):return httpx.Response(200,headers={'Content-Type':'application/json'},content=json.dumps(self.data).encode())
        self.v=IntrospectionVerifier(issuer=ISS,audience=AUD,endpoint=ISS+'/introspect',client_id='resource',client_secret='fixture',access_only_reviewed=True,transport=httpx.MockTransport(handle),assurance_policy=policy())
    async def test_valid(self):
        a=await self.v.verify('fixture');self.assertEqual(a.expires_at,self.data['auth_time']+60)
    async def test_denied_after_revoke(self):
        v=self.v.bind('fixture');await v();self.data['active']=False
        with self.assertRaises(RouteDenied):await v()
    async def test_wrong_assurance(self):
        self.data['acr']='other'
        with self.assertRaises(RouteDenied):await self.v.verify('fixture')
    async def test_missing_auth_time(self):
        del self.data['auth_time']
        with self.assertRaises(RouteDenied):await self.v.verify('fixture')
    async def test_fresh_access_token_not_fresh_login(self):
        self.data['auth_time']=int(time.time())-61
        with self.assertRaises(RouteDenied):await self.v.verify('fixture')
