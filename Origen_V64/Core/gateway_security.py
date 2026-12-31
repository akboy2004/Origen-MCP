"""V10 opt-in authorization boundary for the V8/V9 routers.
Trusted in-process host integration ONLY. No OAuth token parsing, no network
listener, no implicit authentication and no operating-system sandbox.
"""
from __future__ import annotations
import asyncio
import inspect
import math
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from types import MappingProxyType
from universal_router import RouteDenied

ACTIONS=frozenset({'discover','call','connect','capabilities','list_resources',
                   'read_resource','list_templates','discover_template',
                   'list_prompts','get_prompt'})

def _string(x,limit=8192):
    return isinstance(x,str) and 0<len(x)<=limit and not any(ord(c)<32 or ord(c)==127 for c in x)

def _strings(x):
    return isinstance(x,frozenset) and all(_string(v) for v in x)

@dataclass(frozen=True)
class VerifiedAccess:
    """Normalized facts from a trusted access-token verifier, NOT decoded claims.
    Opaque tokens can be supported by the host using verified introspection.
    The verifier must independently enforce signature/active status, token type,
    not-before, issuer and audience, and reject ID tokens. No raw token here.
    credential_id is a stable opaque identifier for this credential, not the token.
    """
    issuer: str
    subject: str = field(repr=False)
    client_id: str = field(repr=False)
    audiences: frozenset[str]
    scopes: frozenset[str]
    expires_at: float
    credential_id: str = field(repr=False)
    def __post_init__(self):
        if not all(_string(v) for v in (self.issuer,self.subject,self.client_id,self.credential_id)):
            raise ValueError('Invalid verified identity')
        if not _strings(self.audiences) or not self.audiences or not _strings(self.scopes):
            raise ValueError('Invalid verified grants')
        if type(self.expires_at) not in (int,float) or not math.isfinite(self.expires_at):
            raise ValueError('Invalid expiry')
    @property
    def identity(self): return self.issuer,self.subject,self.client_id

@dataclass(frozen=True)
class Grant:
    server_id: str
    action: str
    keys: frozenset[str] = frozenset()
    all_keys: bool = False
    required_scopes: frozenset[str] = frozenset()
    def __post_init__(self):
        if not _string(self.server_id,64) or self.action not in ACTIONS or not _strings(self.keys) or not _strings(self.required_scopes) or type(self.all_keys) is not bool:
            raise ValueError('Invalid local grant')
    def permits(self,server,action,key,scopes):
        return (self.server_id==server and self.action==action and self.required_scopes<=scopes
                and (key is None and not self.keys or key is not None and (self.all_keys or key in self.keys)))

class _Handle:
    __slots__=() # opaque identity-based key, not an HTTP session ID or bearer credential

@dataclass(frozen=True)
class _Active:
    access: VerifiedAccess
    verify: object = field(repr=False)
    deadline: float
    generation: int

class GatewaySecurity:
    """Policy and bounded request contexts, to be used on a single event loop.
    Local operator configures identities and grants; no remote registration.
    A trusted verifier closure is called again at every authorization checkpoint.
    Rechecking verified facts is not a substitute for provider revocation support.
    """
    def __init__(self,issuer,audience,policies,*,max_active=64,request_seconds=3600,verify_timeout=10):
        if not _string(issuer) or not _string(audience): raise ValueError('Exact issuer and audience required')
        if type(max_active) is not int or not 1<=max_active<=4096: raise ValueError('Invalid active budget')
        for n in (request_seconds,verify_timeout):
            if type(n) not in (int,float) or not math.isfinite(n) or not 0<n<=86400: raise ValueError('Invalid time budget')
        local={}
        for identity,grants in policies.items():
            if not isinstance(identity,tuple) or len(identity)!=3 or identity[0]!=issuer or not all(_string(v) for v in identity): raise ValueError('Invalid local identity')
            if not isinstance(grants,tuple) or any(not isinstance(g,Grant) for g in grants): raise ValueError('Use immutable local grants')
            local[identity]=grants
        self.issuer=issuer; self.audience=audience; self.policies=MappingProxyType(local)
        self.max_active=max_active; self.request_seconds=request_seconds; self.verify_timeout=verify_timeout
        self._active={}; self._opening=0; self._disabled=set(); self._generation={k:0 for k in local}
    def _valid(self,a):
        return (isinstance(a,VerifiedAccess) and a.issuer==self.issuer and self.audience in a.audiences
                and a.identity in self.policies and a.identity not in self._disabled and a.expires_at>time.time())
    async def _verify(self,verify):
        try:
            async with asyncio.timeout(self.verify_timeout):
                result=verify()
                # Require an async verifier; synchronous network verification can block the event loop.
                if not inspect.isawaitable(result): raise ValueError('Async verifier required')
                result=await result
                if not self._valid(result): raise ValueError('Invalid access')
                return result
        except Exception:
            raise RouteDenied('Authorization required') from None
    @asynccontextmanager
    async def request(self,verify):
        if not callable(verify) or len(self._active)+self._opening>=self.max_active:
            raise RouteDenied('Authorization unavailable')
        self._opening+=1
        try:
            access=await self._verify(verify)
            handle=_Handle()
            self._active[handle]=_Active(access,verify,time.monotonic()+self.request_seconds,self._generation[access.identity])
        finally: self._opening-=1
        try: yield handle
        finally: self._active.pop(handle,None)
    async def pin_operation(self,verify):
        """Bind a multi-request local workflow to one admitted credential and epoch.
        Each nested route still establishes its own bounded request and grants.
        """
        async with self.request(verify) as handle:
            entry=self._active[handle]
            epoch=getattr(self,'_epoch',None)
        return self._pin_verified(entry,epoch)
    def _pin_verified(self,entry,epoch):
        async def bound():
            fresh=await self._verify(entry.verify)
            self._check_pin(entry,epoch,fresh)
            return fresh
        return bound
    def _check_pin(self,entry,epoch,fresh):
        initial=entry.access
        if (time.monotonic()>=entry.deadline or not self._valid(initial)
                or not self._valid(fresh) or (fresh.identity,fresh.credential_id,fresh.scopes)!=(initial.identity,initial.credential_id,initial.scopes)
                or self._generation.get(initial.identity)!=entry.generation
                or getattr(self,'_epoch',None)!=epoch or getattr(self,'audit_failed',False)):
            raise RouteDenied('Operation authorization changed')
    def _current(self,h,entry):
        return (self._active.get(h) is entry and time.monotonic()<entry.deadline and self._valid(entry.access)
                and self._generation[entry.access.identity]==entry.generation)
    async def authorize(self,principal,server_id,action,key=None):
        if type(principal) is not _Handle or action not in ACTIONS: return False
        entry=self._active.get(principal)
        if entry is None or not self._current(principal,entry): return False
        try: fresh=await self._verify(entry.verify)
        except RouteDenied: return False
        # A refresh gets a NEW request context; no identity/credential substitution
        # in an active operation. Scope reductions take effect at once.
        if not self._current(principal,entry) or fresh.identity!=entry.access.identity or fresh.credential_id!=entry.access.credential_id: return False
        scopes=entry.access.scopes & fresh.scopes
        return any(g.permits(server_id,action,key,scopes) for g in self.policies[fresh.identity])
    def revoke_identity(self,identity):
        """Local administrator emergency kill switch. Does not revoke provider token."""
        if identity not in self.policies: raise ValueError('Unknown local identity')
        self._disabled.add(identity); self._generation[identity]+=1
    def enable_identity(self,identity):
        if identity not in self.policies: raise ValueError('Unknown local identity')
        self._disabled.discard(identity)

class LegacySessionBindings:
    """Optional host-side legacy session binding. Not used for stateless MCP.
    Host must run real per-request authentication first and bind only host-generated
    unpredictable session IDs. Never use session IDs as authentication credentials.
    """
    def __init__(self,security,*,capacity=128,ttl=3600):
        if not isinstance(security,GatewaySecurity) or type(capacity) is not int or not 1<=capacity<=4096 or type(ttl) not in (int,float) or not math.isfinite(ttl) or not 0<ttl<=86400: raise ValueError('Invalid binding settings')
        self.security=security; self.capacity=capacity; self.ttl=ttl; self._bindings={}
    async def _identity(self,handle):
        if type(handle) is not _Handle: raise RouteDenied('Session unavailable')
        entry=self.security._active.get(handle)
        if entry is None or not self.security._current(handle,entry): raise RouteDenied('Session unavailable')
        fresh=await self.security._verify(entry.verify)
        if not self.security._current(handle,entry) or fresh.identity!=entry.access.identity or fresh.credential_id!=entry.access.credential_id: raise RouteDenied('Session unavailable')
        return fresh.identity,entry.generation
    def _prune(self):
        now=time.monotonic()
        for key,(_,_,deadline) in list(self._bindings.items()):
            if deadline<=now: self._bindings.pop(key,None)
    async def bind(self,handle,session_id):
        if not _string(session_id,512): raise RouteDenied('Session unavailable')
        identity,generation=await self._identity(handle)
        self._prune()
        if session_id in self._bindings or len(self._bindings)>=self.capacity: raise RouteDenied('Session unavailable')
        self._bindings[session_id]=(identity,generation,time.monotonic()+self.ttl)
    async def check(self,handle,session_id):
        if not _string(session_id,512): return False
        try: identity,generation=await self._identity(handle)
        except RouteDenied: return False
        self._prune(); binding=self._bindings.get(session_id)
        return binding is not None and binding[:2]==(identity,generation)
    async def close(self,handle,session_id):
        if not await self.check(handle,session_id): return False
        self._bindings.pop(session_id,None); return True
