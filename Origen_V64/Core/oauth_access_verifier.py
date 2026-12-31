"""Opt-in RFC 9068 JWT verifier for a reviewed issuer with pinned RSA public keys.
Not an OAuth authorization server and not a GitHub/FastMCP opaque-token adapter.
Never use an unverified token claim as identity. Provider revocation is a separate
trusted async callback; no automatic remote key fetching or token forwarding.
"""
import hashlib, asyncio, math, time, json, base64, re
from types import MappingProxyType
from gateway_security import VerifiedAccess
from universal_router import RouteDenied
from auth_assurance import reviewed_policy
from oauth_fields60 import scope_set, reviewed_https

def _canonical_bytes(segment):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', segment): raise ValueError('Invalid JWT encoding')
    raw=base64.urlsafe_b64decode(segment+'='*(-len(segment)%4))
    if base64.urlsafe_b64encode(raw).decode().rstrip('=')!=segment: raise ValueError('Noncanonical JWT encoding')
    return raw

def _strict_segment(segment):
    raw=_canonical_bytes(segment)
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise ValueError('Duplicate JSON member')
            out[k]=v
        return out
    def invalid(value): raise ValueError('Nonfinite JSON value')
    obj=json.loads(raw.decode('utf-8'),object_pairs_hook=unique,parse_constant=invalid)
    if not isinstance(obj,dict): raise ValueError('JWT object required')
    return obj

class JWTAccessVerifier:
    def __init__(self, issuer, audience, keys, *, active_check=None, require_active=True, assurance_policy=None):
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
        if not isinstance(issuer,str) or not issuer.startswith('https://') or not isinstance(audience,str) or not audience or not keys or (require_active and not callable(active_check)): raise ValueError('Reviewed issuer, audience, keys and revocation policy required')
        self.assurance_policy=reviewed_policy(assurance_policy,issuer,audience)
        if self.assurance_policy is not None and not callable(active_check): raise ValueError('Active verification required with assurance')
        reviewed_https(issuer)
        if type(require_active) is not bool:raise ValueError('Explicit active policy required')
        parsed={}
        for kid,pem in keys.items():
            key=load_pem_public_key(pem)
            if not isinstance(kid,str) or not kid or not isinstance(key,RSAPublicKey) or key.key_size<2048: raise ValueError('RSA public key >=2048 bits required')
            parsed[kid]=key
        self.issuer=issuer; self.audience=audience; self.keys=MappingProxyType(parsed);self.active_check=active_check
    async def verify(self,token):
        import jwt
        try:
            if not isinstance(token,str) or not 0<len(token)<=32768: raise ValueError
            parts=token.split('.')
            if len(parts)!=3: raise ValueError
            header=_strict_segment(parts[0])
            _strict_segment(parts[1])
            _canonical_bytes(parts[2])
            if header.get('alg')!='RS256' or header.get('typ','').lower() not in ('at+jwt','application/at+jwt') or any(k in header for k in ('jku','jwk','x5u','crit')): raise ValueError
            key=self.keys[header['kid']]
            claims=jwt.decode(token,key,algorithms=['RS256'],issuer=self.issuer,audience=self.audience,options={'require':['iss','sub','aud','exp','iat','jti','client_id']})
            for k in ('exp','iat','nbf'):
                if k in claims and (type(claims[k]) not in (int,float) or not math.isfinite(claims[k])): raise ValueError
            now=time.time()
            if claims['exp']<=now or claims['iat']>now or claims.get('nbf',now)>now: raise ValueError
            for k in ('sub','jti','client_id'):
                if not isinstance(claims[k],str) or not claims[k]: raise ValueError
            if 'cnf' in claims: raise ValueError # sender-constrained tokens require proof validation by host
            scope=claims.get('scope','')
            if not isinstance(scope,str): raise ValueError
            aud=claims['aud']; aud=[aud] if isinstance(aud,str) else aud
            if not isinstance(aud,list) or not all(isinstance(x,str) and x for x in aud) or self.audience not in aud: raise ValueError
            result=VerifiedAccess(self.issuer,claims['sub'],claims['client_id'],frozenset(aud),scope_set(scope),claims['exp'],hashlib.sha256(token.encode('ascii')).hexdigest())
            if self.active_check is not None:
                async with asyncio.timeout(8):
                    if await self.active_check(token) is not True: raise ValueError
            if self.assurance_policy is not None: result=self.assurance_policy.restrict(result,claims)
            if result.expires_at<=time.time(): raise ValueError
            return result
        except Exception: raise RouteDenied('Invalid or inactive access token') from None
    def bind(self,token):
        async def verify():return await self.verify(token)
        return verify
