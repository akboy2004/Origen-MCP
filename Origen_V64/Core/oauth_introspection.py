"""Strict RFC 7662 access-token introspection for a locally reviewed provider.
Requires provider to guarantee active responses are ACCESS tokens, not refresh/ID tokens.
No authorization server, redirect, token cache, or automatic provider discovery.
"""
import asyncio, hashlib, json, math, time
from urllib.parse import urlsplit
from gateway_security import VerifiedAccess
from universal_router import RouteDenied
from auth_assurance import reviewed_policy
from oauth_fields60 import scope_set, reviewed_https

class IntrospectionVerifier:
    def __init__(self, *, issuer, audience, endpoint, client_id, client_secret, access_only_reviewed=False, transport=None, assurance_policy=None):
        for url in (issuer,endpoint):
            reviewed_https(url)
            p=urlsplit(url)
            if p.scheme!='https' or not p.hostname or p.username or p.password or p.fragment or p.query: raise ValueError('Reviewed HTTPS URL required')
        if access_only_reviewed is not True or not all(isinstance(x,str) and x and len(x)<=8192 for x in (audience,client_id,client_secret)):
            raise ValueError('Reviewed access-only provider and resource credentials required')
        self.assurance_policy=reviewed_policy(assurance_policy,issuer,audience)
        self.issuer=issuer; self.audience=audience; self.endpoint=endpoint; self._client=client_id; self._secret=client_secret; self._transport=transport
    async def verify(self,token):
        import httpx
        from urllib.parse import quote_plus
        try:
            if not isinstance(token,str) or not 0<len(token)<=32768 or not token.isascii() or any(ord(c)<=32 or ord(c)>=127 for c in token): raise ValueError
            # TLS verification on; no environment proxy, redirects, or cache. Optional transport is trusted test/host injection ONLY.
            async with asyncio.timeout(10):
                async with httpx.AsyncClient(transport=self._transport,verify=True,trust_env=False,follow_redirects=False,timeout=8) as client:
                    async with client.stream('POST',self.endpoint,auth=(quote_plus(self._client),quote_plus(self._secret)),data={'token':token,'token_type_hint':'access_token'},headers={'Accept':'application/json','Accept-Encoding':'identity','Cache-Control':'no-store'}) as resp:
                        if resp.status_code!=200 or resp.headers.get('content-type','').split(';')[0].strip().lower()!='application/json' or resp.headers.get('content-encoding','identity').lower()!='identity': raise ValueError
                        raw=bytearray()
                        async for chunk in resp.aiter_bytes(chunk_size=8192):
                            if len(raw)+len(chunk)>65536: raise ValueError
                            raw.extend(chunk)
            def strict(pairs):
                d={}
                for k,v in pairs:
                    if k in d: raise ValueError
                    d[k]=v
                return d
            def invalid(value): raise ValueError('Nonfinite JSON value')
            c=json.loads(raw,object_pairs_hook=strict,parse_constant=invalid)
            if c.get('active') is not True or c.get('iss')!=self.issuer or c.get('token_type','').lower()!='bearer' or 'cnf' in c: raise ValueError
            aud=c['aud']; aud=[aud] if isinstance(aud,str) else aud
            if not isinstance(aud,list) or not all(isinstance(x,str) and x for x in aud) or self.audience not in aud: raise ValueError
            now=time.time()
            for k in ('exp','iat','nbf'):
                if k=='exp' or k in c:
                    if type(c[k]) not in (int,float) or not math.isfinite(c[k]): raise ValueError
            if c['exp']<=now or c.get('nbf',now)>now or c.get('iat',now)>now: raise ValueError
            if not isinstance(c.get('scope'),str): raise ValueError
            result=VerifiedAccess(self.issuer,c['sub'],c['client_id'],frozenset(aud),scope_set(c['scope']),c['exp'],hashlib.sha256(token.encode('ascii')).hexdigest())
            if self.assurance_policy is not None: result=self.assurance_policy.restrict(result,c)
            if result.expires_at<=time.time(): raise ValueError
            return result
        except Exception: raise RouteDenied('Invalid or inactive access token') from None
    def bind(self,token):
        async def verify(): return await self.verify(token)
        return verify
