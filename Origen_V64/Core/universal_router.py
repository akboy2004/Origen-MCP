"""Opt-in universal MCP routing core. Local trusted configuration only.
No network listener, credential parsing, automatic retries or public registrations.
The caller must supply real request-scoped authorization, not a client claim.
"""
from __future__ import annotations
import asyncio
import inspect
import json
import math
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Callable

class RouteDenied(PermissionError): pass
class RouteBusy(RuntimeError): pass
class RouteFailure(RuntimeError): pass

@dataclass(frozen=True)
class ServerRoute:
    server_id: str
    connect: Callable = field(repr=False)  # trusted async context manager, yielding initialized session
    tools: frozenset[str] = frozenset()
    allow_all_tools: bool = False  # explicit local opt-in; includes mutating tools
    concurrency: int = 1
    timeout: float = 240
    max_result_bytes: int = 64 * 1024 * 1024
    max_argument_bytes: int = 2 * 1024 * 1024
    max_pages: int = 100
    max_tools: int = 10000
    def __post_init__(self):
        if not isinstance(self.server_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', self.server_id):
            raise ValueError('Invalid server ID')
        if not callable(self.connect) or type(self.allow_all_tools) is not bool:
            raise ValueError('Invalid local configuration')
        if not isinstance(self.tools, frozenset) or any(not isinstance(x,str) or not x or len(x)>1024 for x in self.tools):
            raise ValueError('Use explicit immutable tool names')
        for value, upper in [(self.concurrency,32),(self.max_result_bytes,512*1024*1024),(self.max_argument_bytes,64*1024*1024),(self.max_pages,1000),(self.max_tools,100000)]:
            if type(value) is not int or not 1 <= value <= upper: raise ValueError('Invalid route budget')
        if isinstance(self.timeout,bool) or not isinstance(self.timeout,(int,float)) or not math.isfinite(self.timeout) or not 1 <= self.timeout <= 3600:
            raise ValueError('Invalid route timeout')
    def permits(self,name):
        return self.allow_all_tools or name in self.tools


def _field(obj, *names, default=None):
    for name in names:
        if isinstance(obj,dict) and name in obj: return obj[name]
        if hasattr(obj,name): return getattr(obj,name)
    return default


def _json_bytes(obj, limit):
    try:
        if hasattr(obj,'model_dump_json'):
            raw = obj.model_dump_json(by_alias=True)
        else:
            raw = json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))
        size = len(raw.encode('utf-8'))
    except (ValueError,TypeError,UnicodeError,RecursionError,OverflowError):
        raise RouteFailure('Invalid JSON data') from None
    if size > limit: raise RouteFailure('Payload exceeds configured budget; no truncation performed')
    return size

class UniversalRouter:
    """One upstream session per operation for lifecycle and identity isolation.
    Independent routes can run concurrently. No retry of uncertain tool calls.
    Construct and use on one event loop; connection pooling is future work.
    """
    def __init__(self,routes,authorize,*,max_pending=32):
        if not callable(authorize): raise ValueError('Authorization callback required')
        if type(max_pending) is not int or not 1 <= max_pending <= 256: raise ValueError('Invalid pending budget')
        registry={}
        for route in routes:
            if not isinstance(route,ServerRoute) or route.server_id in registry: raise ValueError('Invalid or duplicate route')
            registry[route.server_id]=route
        self.routes=MappingProxyType(registry)
        self._authorize=authorize
        self._limits={k:asyncio.Semaphore(r.concurrency) for k,r in registry.items()}
        self._pending=0
        self._max_pending=max_pending
    async def _check(self,principal,server_id,action,tool=None):
        # principal originates from the authenticated host, never tool arguments.
        try:
            allowed=self._authorize(principal,server_id,action,tool)
            if inspect.isawaitable(allowed): allowed=await allowed
        except Exception:
            raise RouteDenied('Authorization required') from None
        if allowed is not True: raise RouteDenied('Authorization required')
    def _route(self,server_id):
        if not isinstance(server_id,str) or server_id not in self.routes:
            raise RouteDenied('Route unavailable')
        return self.routes[server_id]
    async def list_servers(self,principal):
        allowed=[]
        for server_id in self.routes:
            try: await self._check(principal,server_id,'discover')
            except RouteDenied: continue
            allowed.append(server_id)
        return allowed
    @asynccontextmanager
    async def _session(self,principal,route,action,tool=None):
        if self._pending>=self._max_pending: raise RouteBusy('Gateway busy; retry later')
        self._pending+=1
        try:
            async with asyncio.timeout(route.timeout):
                await self._check(principal,route.server_id,action,tool)
                async with self._limits[route.server_id]:
                    await self._check(principal,route.server_id,action,tool)
                    async with route.connect() as session:
                        await self._check(principal,route.server_id,action,tool)
                        yield session
                    await self._check(principal,route.server_id,action,tool)
        except (RouteDenied,RouteBusy,RouteFailure): raise
        except ExceptionGroup as group:
            # SDK/AnyIO context managers may group a route denial when leaving
            # their task group. Preserve pure denial without leaking details;
            # mixed transport failures remain uncertain, not retryable.
            denied,other=group.split(RouteDenied)
            if denied is not None and other is None:
                raise RouteDenied('Authorization required') from None
            raise RouteFailure('Upstream operation failed; inspect local logs before retrying') from None
        except TimeoutError: raise RouteFailure('Operation timed out; verify upstream state before retrying') from None
        except Exception: raise RouteFailure('Upstream operation failed; inspect local logs before retrying') from None
        finally: self._pending-=1
    async def _discover(self,session,route):
        names={}; cursor=None; seen=set(); total=0; size=0
        for _ in range(route.max_pages):
            page=await session.list_tools(**({} if cursor is None else {'cursor':cursor}))
            items=_field(page,'tools')
            if not isinstance(items,(list,tuple)): raise RouteFailure('Invalid tool listing')
            size+=_json_bytes(page,route.max_result_bytes)
            if size>route.max_result_bytes: raise RouteFailure('Discovery exceeds configured budget')
            for item in items:
                name=_field(item,'name')
                if not isinstance(name,str) or not name or len(name)>1024 or name in names:
                    raise RouteFailure('Invalid or duplicate upstream tool name')
                names[name]=item
                total+=1
                if total>route.max_tools: raise RouteFailure('Tool discovery exceeds configured budget')
            cursor=_field(page,'nextCursor','next_cursor')
            if cursor is None: return names
            if not isinstance(cursor,str) or not cursor or len(cursor)>8192 or cursor in seen:
                raise RouteFailure('Invalid upstream pagination')
            seen.add(cursor)
        raise RouteFailure('Tool pagination exceeds configured budget')
    async def list_tools(self,principal,server_id):
        route=self._route(server_id)
        async with self._session(principal,route,'discover') as session:
            items=await self._discover(session,route)
            permitted=[]
            for name,item in items.items():
                if route.permits(name):
                    try: await self._check(principal,server_id,'call',name)
                    except RouteDenied: continue
                    permitted.append(item)  # original metadata and schema, no renaming
            return permitted
    async def call_tool(self,principal,server_id,name,arguments=None,*,progress_callback=None):
        route=self._route(server_id)
        if not isinstance(name,str) or not name or len(name)>1024 or not route.permits(name):
            raise RouteDenied('Tool unavailable')
        if arguments is None: arguments={}
        if not isinstance(arguments,dict): raise RouteFailure('Tool arguments must be a JSON object')
        _json_bytes(arguments,route.max_argument_bytes)
        # Snapshot caller-owned JSON so mutation during awaits cannot alter the request.
        try: args=json.loads(json.dumps(arguments,ensure_ascii=False,allow_nan=False))
        except (ValueError,TypeError,RecursionError): raise RouteFailure('Invalid arguments') from None
        async with self._session(principal,route,'call',name) as session:
            available=await self._discover(session,route)
            if name not in available: raise RouteDenied('Tool unavailable')
            await self._check(principal,server_id,'call',name)
            kwargs={'arguments':args}
            if progress_callback is not None:
                async def relay(*a,**kw):
                    await self._check(principal,server_id,'call',name)
                    await progress_callback(*a,**kw)
                kwargs['progress_callback']=relay
            result=await session.call_tool(name,**kwargs)
            _json_bytes(result,route.max_result_bytes)
            await self._check(principal,server_id,'call',name)
            return result  # exact typed result, including native content, error flag, structured data, metadata
