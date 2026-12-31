"""Opt-in strict managed admission with provider assurance and audit.
Local trusted host only. All exposed routes must use this one security instance.
Prevents accidental fallback to arbitrary verifier callbacks in host integration;
not a security boundary against malicious Python inside the same process.
"""
from dataclasses import dataclass, field
from persistent_audit import AuditedManagedSecurity
from oauth_access_verifier import JWTAccessVerifier
from oauth_introspection import IntrospectionVerifier
from auth_assurance import AssurancePolicy
from universal_router import RouteDenied
from gateway_security import VerifiedAccess

@dataclass(frozen=True, repr=False)
class _BoundCredential:
    owner: object = field(repr=False)
    token: str = field(repr=False)
    expected: VerifiedAccess | None = field(default=None,repr=False)
    operation: tuple | None = field(default=None,repr=False)
    async def __call__(self):
        result=await self.owner._verify_token(self.token)
        if self.expected is not None and (not isinstance(result,VerifiedAccess) or (result.identity,result.credential_id,result.scopes)!=(self.expected.identity,self.expected.credential_id,self.expected.scopes)):
            raise RouteDenied('Bound credential changed')
        if self.operation is not None:
            self.owner._check_pin(*self.operation,result)
        return result

class AssuredManagedSecurity(AuditedManagedSecurity):
    def __init__(self,issuer,audience,policies,*,provider_verifier,**kwargs):
        if (type(provider_verifier) not in (JWTAccessVerifier,IntrospectionVerifier)
                or type(provider_verifier.assurance_policy) is not AssurancePolicy
                or (provider_verifier.issuer,provider_verifier.audience)!=(issuer,audience)):
            raise ValueError('Reviewed provider verifier with assurance required')
        self._provider=provider_verifier
        self._assurance=provider_verifier.assurance_policy
        super().__init__(issuer,audience,policies,**kwargs)
    def bind_token(self,token,*,expected=None):
        """Only bind the actual bearer received by the trusted transport host.
        Never pass this object to MCP tools, logs, or remote clients.
        """
        if type(token) is not str or not 0<len(token)<=32768 or not token.isascii() or any(not 32<ord(c)<127 for c in token):
            raise RouteDenied('Authorization required')
        if expected is not None and (type(expected) is not VerifiedAccess or not self._valid(expected)):
            raise RouteDenied('Verified request binding required')
        return _BoundCredential(self,token,expected)
    def _pin_verified(self,entry,epoch):
        # Do not wrap this credential in an arbitrary verifier callable: strict
        # route admission intentionally rejects those. Reuse only the already
        # admitted, exact provider credential, and preserve earlier pin constraints.
        verify=entry.verify
        if type(verify) is not _BoundCredential or verify.owner is not self:
            raise RouteDenied('Bound provider credential required')
        # A previously pinned operation must not be extended/rebound.
        if verify.operation is not None:
            return verify
        return _BoundCredential(self,verify.token,entry.access,(entry,epoch))
    async def _verify_token(self,token):
        if (self._provider.assurance_policy is not self._assurance
                or (self._provider.issuer,self._provider.audience)!=(self.issuer,self.audience)
                or (type(self._provider) is JWTAccessVerifier and not callable(self._provider.active_check))):
            raise RouteDenied('Provider review required')
        result=await self._provider.verify(token)
        if self._provider.assurance_policy is not self._assurance:
            raise RouteDenied('Provider review required')
        return result
    async def _verify(self,verify):
        if type(verify) is not _BoundCredential or verify.owner is not self:
            raise RouteDenied('Bound provider credential required')
        return await super()._verify(verify)
