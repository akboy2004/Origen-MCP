"""Bounded, in-memory sessions for the local staging transport only.
Single event loop; no token storage, no public listener, no reconnect replay.
"""
from dataclasses import dataclass, field
import secrets
import time
from universal_router import RouteDenied, RouteBusy

@dataclass(eq=False)
class LocalSession:
    key: str = field(repr=False)
    binding: tuple = field(repr=False)
    deadline: float
    ready: bool = False
    negotiated: frozenset = frozenset()
    active_ids: set = field(default_factory=set, repr=False)

class LocalSessions:
    def __init__(self, *, capacity=64, per_identity=8, lifetime=900, clock=time.monotonic):
        if any(type(x) is not int for x in (capacity,per_identity,lifetime)) or not 1<=per_identity<=capacity<=4096 or not 1<=lifetime<=86400:
            raise ValueError('Invalid session limits')
        self.capacity=capacity; self.per_identity=per_identity; self.lifetime=lifetime
        self.clock=clock; self._entries={}
    @staticmethod
    def binding(access,epoch,generation):
        return (access.identity,access.credential_id,access.scopes,epoch,generation)
    def _prune(self):
        now=self.clock()
        for key,s in tuple(self._entries.items()):
            if now>=s.deadline: del self._entries[key]
    def create(self,binding):
        self._prune()
        if len(self._entries)>=self.capacity or sum(x.binding[0]==binding[0] for x in self._entries.values())>=self.per_identity:
            raise RouteBusy('Session capacity reached')
        key=secrets.token_urlsafe(32)
        while key in self._entries: key=secrets.token_urlsafe(32)
        s=LocalSession(key,binding,self.clock()+self.lifetime)
        self._entries[key]=s
        return s
    def get(self,key,binding):
        self._prune()
        s=self._entries.get(key)
        if s is None or s.binding!=binding: raise RouteDenied('Session unavailable')
        return s
    def check(self,s,binding):
        if self.get(s.key,binding) is not s: raise RouteDenied('Session unavailable')
    def close(self,s,binding):
        self.check(s,binding); del self._entries[s.key]
    def reserve(self,s,binding,rid):
        self.check(s,binding)
        if not s.ready: raise RouteDenied('Session initialization required')
        # Only concurrent duplicate IDs, not an exactly-once execution guarantee.
        if rid in s.active_ids: raise RouteBusy('Request already in flight')
        s.active_ids.add(rid)
    def release(self,s,rid): s.active_ids.discard(rid)
