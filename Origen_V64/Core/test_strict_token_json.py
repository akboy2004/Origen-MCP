import base64,json,time,unittest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from test_oauth_access_verifier import TestJWT
from oauth_access_verifier import RouteDenied

class StrictJWT(TestJWT):
    def signed(self,header,payload):
        enc=lambda x:base64.urlsafe_b64encode(x).rstrip(b'=')
        data=enc(header.encode())+b'.'+enc(payload.encode())
        return (data+b'.'+enc(self.key.sign(data,padding.PKCS1v15(),hashes.SHA256()))).decode()
    def payload(self):
        return json.dumps(dict(iss='https://issuer.example',aud='https://mcp.example/mcp',sub='owner',client_id='client',iat=int(time.time()),exp=int(time.time()+120),jti='one',scope='read'))
    async def test_duplicate_header(self):
        with self.assertRaises(RouteDenied):await self.v.verify(self.signed('{"alg":"RS256","kid":"bad","kid":"one","typ":"at+jwt"}',self.payload()))
    async def test_duplicate_claim(self):
        with self.assertRaises(RouteDenied):await self.v.verify(self.signed('{"alg":"RS256","kid":"one","typ":"at+jwt"}',self.payload()[:-1]+',"sub":"owner"}'))
    async def test_nonfinite_nested(self):
        with self.assertRaises(RouteDenied):await self.v.verify(self.signed('{"alg":"RS256","kid":"one","typ":"at+jwt"}',self.payload()[:-1]+',"extra":{"x":NaN}}'))
    async def test_signed_valid(self):
        self.assertEqual((await self.v.verify(self.signed('{"alg":"RS256","kid":"one","typ":"at+jwt"}',self.payload()))).subject,'owner')
