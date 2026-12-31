import time, base64
from test_oauth_access_verifier import TestJWT
from oauth_access_verifier import RouteDenied

class CanonicalJWTTests(TestJWT):
    async def test_signature_alias_rejected(self):
        token=self.token(); head,body,sig=token.split('.')
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
        alias=sig[:-1]+alphabet[alphabet.index(sig[-1])+1]
        self.assertEqual(base64.urlsafe_b64decode(sig+'=='),base64.urlsafe_b64decode(alias+'=='))
        await self.v.verify(token)
        with self.assertRaises(RouteDenied): await self.v.verify('.'.join((head,body,alias)))
    async def test_padded_signature_rejected(self):
        with self.assertRaises(RouteDenied): await self.v.verify(self.token()+'==')
    async def test_fractional_future_claims(self):
        # Freeze verifier and PyJWT clocks at the same fractional instant.
        from unittest.mock import patch
        from datetime import datetime, timezone
        now=1800000000.1
        for claim in ('iat','nbf'):
            token=self.token({'iat':now-1,'exp':now+100,claim:now+0.5})
            with patch('oauth_access_verifier.time.time',return_value=now), patch('jwt.api_jwt.datetime') as clock:
                clock.now.return_value=datetime.fromtimestamp(now,timezone.utc)
                with self.assertRaises(RouteDenied): await self.v.verify(token)
