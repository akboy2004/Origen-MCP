import asyncio, time, unittest
from contextlib import asynccontextmanager
from unittest.mock import patch
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from secure_connectivity import ConnectivityMonitor
from test_v37_connectivity import endpoint
from auth_assurance import AssurancePolicy
from oauth_access_verifier import JWTAccessVerifier
from failover_session import FreshSessionFailover
from universal_router import RouteDenied

class FailoverTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        cls.pem=cls.key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo)
    def setUp(self):
        self.a=endpoint(); self.b=endpoint('device.example.net','tailscale-funnel')
        self.t=0; self.ok=True; self.active=True; self.n=0
        self.status={e.url:'negative_probe_passed' for e in (self.a,self.b)}
        self.monitor=ConnectivityMonitor((self.a,self.b),gate=lambda e:self.ok,check=lambda e:self.status[e.url],clock=lambda:self.t)
        async def active(t):return self.active
        self.verifiers={e.url:JWTAccessVerifier(e.issuer,e.audience,{'k':self.pem},active_check=active,assurance_policy=AssurancePolicy(e.issuer,e.audience,frozenset({'reviewed-mfa'}),600,provider_mapping_reviewed=True)) for e in (self.a,self.b)}
        self.ids={e.url:(e.issuer,'owner','client') for e in (self.a,self.b)}
        self.f=FreshSessionFailover(self.monitor,self.verifiers,self.ids,confirm='ENABLE REVIEWED LOCAL FAILOVER')
        self.opened=[]; self.logins=[]; self.closed=[]
        def connector(url,headers):
            self.opened.append((url,headers))
            @asynccontextmanager
            async def context():
                try:yield url
                finally:self.closed.append(url)
            return context
        self.patch=patch('failover_session.HttpConnector',side_effect=connector);self.patch.start();self.addCleanup(self.patch.stop)
    def token(self,e,**kw):
        self.n+=1;now=int(time.time());c={'iss':e.issuer,'aud':e.audience,'sub':'owner','client_id':'client','iat':now,'auth_time':now,'exp':now+300,'jti':str(self.n),'acr':'reviewed-mfa','scope':'mcp'};c.update(kw)
        return jwt.encode(c,self.key,algorithm='RS256',headers={'kid':'k','typ':'at+jwt'})
    async def login(self,e):self.logins.append(e.url);return self.token(e)
    async def test_initial_and_automatic_alternate_fresh_session(self):
        async with self.f.new_session(self.login) as s:self.assertEqual(s,self.a.url)
        self.status[self.a.url]='unavailable';self.t+=30
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(self.login):self.fail()
        self.t+=30
        async with self.f.new_session(self.login) as s:self.assertEqual(s,self.b.url)
        self.assertEqual(self.logins,[self.a.url,self.b.url]);self.assertEqual(self.closed,self.logins)
        self.assertNotEqual(self.opened[0][1],self.opened[1][1])
    async def test_wrong_audience_not_sent(self):
        async def login(e):return self.token(self.b)
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(login):self.fail()
        self.assertFalse(self.opened)
    async def test_multi_audience_not_sent(self):
        async def login(e):return self.token(e,aud=[self.a.url,self.b.url])
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(login):self.fail()
        self.assertFalse(self.opened)
    async def test_wrong_identity_not_sent(self):
        async def login(e):return self.token(e,sub='another')
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(login):self.fail()
        self.assertFalse(self.opened)
    async def test_revoked_during_login(self):
        async def login(e):self.active=False;return self.token(e)
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(login):self.fail()
        self.assertFalse(self.opened)
    async def test_gate_closed_during_login(self):
        async def login(e):self.ok=False;return self.token(e)
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(login):self.fail()
        self.assertFalse(self.opened)
    async def test_credential_reuse_denied(self):
        token=self.token(self.a)
        async def login(e):return token
        async with self.f.new_session(login):pass
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(login):self.fail()
        self.assertEqual(len(self.opened),1)
    async def test_no_retry_on_uncertain_execution(self):
        with self.assertRaises(ConnectionError):
            async with self.f.new_session(self.login):raise ConnectionError('uncertain')
        self.assertEqual(len(self.opened),1);self.assertEqual(len(self.closed),1)
    async def test_concurrent_session_denied(self):
        async with self.f.new_session(self.login):
            with self.assertRaises(RouteDenied):
                async with self.f.new_session(self.login):self.fail()
        self.assertEqual(len(self.opened),1)
    async def test_security_fault_no_login(self):
        self.status[self.a.url]='security_fault'
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(self.login):self.fail()
        self.assertFalse(self.logins);self.assertFalse(self.opened)
    async def test_stale_authentication(self):
        async def login(e):return self.token(e,auth_time=int(time.time())-601)
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(login):self.fail()
        self.assertFalse(self.opened)
    async def test_verifier_configuration_change(self):
        self.verifiers[self.a.url].assurance_policy=None
        with self.assertRaises(RouteDenied):
            async with self.f.new_session(self.login):self.fail()
        self.assertFalse(self.opened)
