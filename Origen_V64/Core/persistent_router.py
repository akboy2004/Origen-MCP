"""V11 opt-in persistent sessions for locally reviewed, fixed-credential routes.
No listener or automatic replay. Use on one event loop. SDK integration is staging.
"""
from __future__ import annotations
import asyncio
import contextvars
import copy
import inspect
import math
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from capability_router import CapabilityRouter
from universal_router import RouteDenied, RouteBusy, RouteFailure


@dataclass(frozen=True)
class PoolPolicy:
    idle_seconds: float = 30
    discovery_ttl: float = 0  # dynamic discovery by default
    reconnect_delay: float = 1
    def __post_init__(self):
        for n, low, high in ((self.idle_seconds, 0.01, 600),
                             (self.discovery_ttl, 0, 60),
                             (self.reconnect_delay, 0, 60)):
            if type(n) not in (int,float) or not math.isfinite(n) or not low <= n <= high:
                raise ValueError('Invalid local pool settings')


@dataclass(eq=False, repr=False)
class _Entry:
    key: tuple
    route: object
    policy: PoolPolicy
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    busy: bool = True
    retired: bool = False
    opened: bool = False
    session: object = None
    task: asyncio.Task | None = None
    cache: object = None
    cache_until: float = 0
    cache_generation: int = 0


class _Lease:
    def __init__(self, entry, action, name, guard):
        self.entry=entry; self.action=action; self.name=name; self.guard=guard
    def __getattr__(self, name):
        if self.entry.retired or self.entry.session is None:
            raise RouteFailure("Upstream session unavailable")
        value=getattr(self.entry.session,name)
        if name not in {"call_tool", "list_tools", "read_resource", "get_prompt", "list_resources", "list_resource_templates", "list_prompts"}:
            return value
        async def guarded(*args,**kwargs):
            await self.guard(name,args,kwargs)
            if self.entry.retired: raise RouteFailure("Upstream session unavailable")
            return await value(*args,**kwargs)
        return guarded


class PersistentRouter(CapabilityRouter):
    """A bounded pool with exclusive leases and explicit host security partitions.

    `partition` is trusted host code, never a tool parameter. It MUST return a
    stable nonsecret identifier unique to the authenticated identity, credential,
    authorization generation and upstream credential/configuration boundary.
    Use a distinct partition per request if cross-request isolation is needed.
    Only enable fixed-credential connectors with no request-bound callbacks.
    Non-opted-in routes retain the V9/V10 lifecycle.
    """
    def __init__(self,routes,authorize,*,pool_policies=None,partition=None,
                 max_connections=8,**kwargs):
        super().__init__(routes,authorize,**kwargs)
        policies=dict(pool_policies or {})
        if any(k not in self.routes or not isinstance(v,PoolPolicy) for k,v in policies.items()):
            raise ValueError('Invalid local pool policy')
        if policies and not callable(partition): raise ValueError('Trusted partition callback required')
        if type(max_connections) is not int or not 1<=max_connections<=64:
            raise ValueError('Invalid connection budget')
        self._policies=policies; self._partition=partition; self._capacity=max_connections
        self._entries=set(); self._closed=False; self._failures={}
        self._metrics=dict(opens=0,reuses=0,connect_failures=0,retirements=0,cache_hits=0)
    async def _key(self,principal,route):
        try:
            key=self._partition(principal,route.server_id)
            if inspect.isawaitable(key): key=await key
            if not isinstance(key,str) or not 0<len(key)<=512 or any(ord(c)<32 for c in key):
                raise ValueError('Invalid partition')
            return route.server_id,key
        except Exception: raise RouteDenied('Session partition unavailable') from None
    def _retire(self,e):
        if not e.retired:
            e.retired=True; e.cache=None; e.changed.set(); self._metrics['retirements']+=1
    async def _worker(self,e):
        # The context manager is entered and exited in this same dedicated task.
        # An empty context prevents accidental capture of request contextvars.
        try:
            async with e.route.connect() as session:
                if e.retired: return
                e.session=session; e.opened=True; self._metrics['opens']+=1; e.ready.set()
                while not e.retired:
                    e.changed.clear()
                    if e.busy:
                        await e.changed.wait()
                    else:
                        try: await asyncio.wait_for(e.changed.wait(), e.policy.idle_seconds)
                        except TimeoutError:
                            if not e.busy: self._retire(e)
        except asyncio.CancelledError: raise
        except Exception:
            if not e.opened and not e.retired:
                self._metrics['connect_failures']+=1
                self._failures[e.key]=time.monotonic()+e.policy.reconnect_delay
                # Bound failure state even under partition churn.
                while len(self._failures)>self._capacity*4:
                    self._failures.pop(next(iter(self._failures)))
        finally:
            self._retire(e); e.session=None; e.ready.set(); self._entries.discard(e)
    async def _acquire(self,key,route):
        if self._closed: raise RouteFailure('Persistent router closed')
        for e in self._entries:
            if e.key==key and not e.busy and not e.retired and e.opened:
                e.busy=True; e.changed.set(); self._metrics['reuses']+=1; return e
        now=time.monotonic()
        for k,v in list(self._failures.items()):
            if v<=now: self._failures.pop(k,None)
        if key in self._failures: raise RouteBusy('Upstream reconnect cooldown; retry later')
        # Cap open sessions as well as operations per upstream. A single-session
        # server must not retain another identity's idle session during a new lease.
        same=[e for e in self._entries if e.route.server_id==route.server_id]
        if len(same)>=route.concurrency:
            idle=[e for e in same if not e.busy or e.retired]
            for e in idle: self._retire(e)
            if idle: await asyncio.wait([e.task for e in idle],timeout=1)
        if sum(e.route.server_id==route.server_id for e in self._entries)>=route.concurrency:
            raise RouteBusy("Upstream session capacity busy; retry later")
        if len(self._entries)>=self._capacity:
            # Close idle sessions of any partition rather than evict active work.
            idle=[e for e in self._entries if not e.busy or e.retired]
            for e in idle: self._retire(e)
            if idle: await asyncio.wait([e.task for e in idle],timeout=1)
        if self._closed: raise RouteFailure('Persistent router closed')
        if len(self._entries)>=self._capacity: raise RouteBusy('Connection pool busy; retry later')
        if sum(e.route.server_id==route.server_id for e in self._entries)>=route.concurrency:
            raise RouteBusy("Upstream session capacity busy; retry later")
        e=_Entry(key,route,self._policies[route.server_id]); self._entries.add(e)
        e.task=asyncio.create_task(self._worker(e),context=contextvars.Context())
        e.task.add_done_callback(lambda _: self._entries.discard(e),context=contextvars.Context())
        try:
            await e.ready.wait()
            if not e.opened or e.retired: raise RouteFailure('Upstream connection failed; retry later')
            return e
        except BaseException:
            self._retire(e)
            if not e.opened and not e.task.done(): e.task.cancel()
            raise
    async def _check_partition(self,principal,route,key):
        if await self._key(principal,route)!=key: raise RouteDenied('Session partition changed')
    @asynccontextmanager
    async def _session(self,principal,route,action,tool=None):
        if self._closed: raise RouteFailure('Persistent router closed')
        if route.server_id not in self._policies:
            async with super()._session(principal,route,action,tool) as s: yield s
            return
        if self._pending>=self._max_pending: raise RouteBusy('Gateway busy; retry later')
        self._pending+=1; e=None; ok=False
        try:
            async with asyncio.timeout(route.timeout):
                await self._check(principal,route.server_id,action,tool)
                key=await self._key(principal,route)
                async with self._limits[route.server_id]:
                    await self._check(principal,route.server_id,action,tool)
                    await self._check_partition(principal,route,key)
                    e=await self._acquire(key,route)
                    await self._check(principal,route.server_id,action,tool)
                    await self._check_partition(principal,route,key)
                    async def guard(method,args,kwargs):
                        await self._check_partition(principal,route,key)
                        action_map={"call_tool":"call","list_tools":"discover",
                            "read_resource":"read_resource","get_prompt":"get_prompt",
                            "list_resources":"list_resources","list_resource_templates":"list_templates",
                            "list_prompts":"list_prompts"}
                        operation=action_map[method]
                        target=args[0] if args and method in {"call_tool","read_resource","get_prompt"} else None
                        # Internal discovery for call_tool follows V8 authorization semantics.
                        if method=="list_tools" and action=="call":
                            operation,target="call",tool
                        elif method=="list_tools" and action=="connect":
                            operation,target="connect",None
                        await self._check(principal,route.server_id,operation,target)
                    yield _Lease(e,action,tool,guard)
                    await self._check(principal,route.server_id,action,tool)
                    await self._check_partition(principal,route,key)
                    ok=True
        except (RouteDenied,RouteBusy,RouteFailure): raise
        except TimeoutError: raise RouteFailure('Operation timed out; verify upstream state before retrying') from None
        except Exception: raise RouteFailure('Upstream operation failed; inspect local logs before retrying') from None
        finally:
            self._pending-=1
            if e is not None:
                if not ok or self._closed: self._retire(e)
                e.busy=False; e.changed.set()
    async def _discover(self,session,route):
        if not isinstance(session,_Lease): return await super()._discover(session,route)
        e=session.entry; ttl=e.policy.discovery_ttl
        # Explicit discovery and unknown tools refresh; cache only successful
        # complete listings. Cached items never bypass per-call authorization.
        if (ttl and session.action=='call' and e.cache is not None
                and time.monotonic()<e.cache_until and session.name in e.cache):
            self._metrics['cache_hits']+=1; return copy.deepcopy(e.cache)
        generation=e.cache_generation
        result=await super()._discover(session,route)
        if ttl and generation==e.cache_generation:
            try: e.cache=copy.deepcopy(result); e.cache_until=time.monotonic()+ttl
            except Exception: e.cache=None
        return result
    def invalidate_discovery(self,server_id):
        """Trusted host event hook (e.g. tools/list_changed); not a remote tool."""
        for e in self._entries:
            if e.route.server_id==server_id: e.cache=None; e.cache_until=0; e.cache_generation+=1
    def health(self):
        """Local aggregate diagnostics; no route IDs, credentials or arguments."""
        return {**self._metrics,'connections':len(self._entries),
                'busy':sum(e.busy for e in self._entries),'pending':self._pending,
                'closed':self._closed}
    async def aclose(self,timeout=5):
        """Host stops accepting requests first. Do not replay interrupted work."""
        self._closed=True
        tasks=[]
        for e in list(self._entries):
            self._retire(e); tasks.append(e.task)
            if not e.opened: e.task.cancel()
        if tasks:
            _,pending=await asyncio.wait(tasks,timeout=timeout)
            for t in pending: t.cancel()
            if pending:
                _,pending=await asyncio.wait(pending,timeout=timeout)
            return not pending
        return True


def gateway_partition(security):
    """Opt-in V10 adapter for fixed local upstream credentials.
    Configuration rotation requires closing/rebuilding the router. Uses V10's
    internal context registry; review on upgrades. Does not accept raw claims.
    """
    import hashlib
    import json
    from gateway_security import GatewaySecurity
    if not isinstance(security,GatewaySecurity): raise ValueError('V10 security required')
    async def partition(handle,server_id):
        entry=security._active.get(handle)
        if entry is None or not security._current(handle,entry): raise RouteDenied('Session unavailable')
        fresh=await security._verify(entry.verify)
        if (not security._current(handle,entry) or fresh.identity!=entry.access.identity
                or fresh.credential_id!=entry.access.credential_id): raise RouteDenied('Session unavailable')
        facts=[fresh.identity,fresh.credential_id,entry.generation,
               sorted(entry.access.scopes & fresh.scopes),server_id]
        return hashlib.sha256(json.dumps(facts,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()
    return partition
