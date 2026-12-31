"""V24 integration: explicit local opt-in to request-associated reverse callbacks.
Uses the existing reviewed configuration and GatewaySecurity. Call from a trusted
remote MCP host; host binds the actual authenticated client callbacks and consent.
No public listener, no fake sampling, no shared callback connection pool.
"""
import asyncio
from pathlib import Path
from contextlib import asynccontextmanager
from dataclasses import replace
from mcp_manager import build_routes, read_json
from gateway_security import GatewaySecurity
from universal_router import UniversalRouter, RouteDenied, RouteBusy
from remote_callbacks import CallbackBridge, v1_callback_connection

class InteractiveGateway:
    def __init__(self,security,config,state,*,approved_servers,max_active=8,env=None,connector_factory=v1_callback_connection):
        if not isinstance(security,GatewaySecurity) or not isinstance(approved_servers,frozenset) or not approved_servers or type(max_active) is not int or not 1<=max_active<=64: raise ValueError('Explicit reviewed host policy required')
        self.security=security;self.config=Path(config);self.state=Path(state);self.env=env;self.factory=connector_factory
        self.receipt=self.state/'approved.json';self.digests=self._digest();self.invalid=False
        routes,_,_=build_routes(self.config,self.state,env=env)
        self.routes={r.server_id:r for r in routes if r.server_id in approved_servers}
        if set(self.routes)!=approved_servers or self._digest()!=self.digests: raise RouteDenied('Reviewed routes unavailable')
        self.slots={sid:asyncio.Semaphore(r.concurrency) for sid,r in self.routes.items()};self.max_active=max_active;self.pending=0
    def _digest(self):return tuple(read_json(p)[1] for p in (self.config,self.receipt))
    def _check_config(self):
        try:self.invalid=self.invalid or self._digest()!=self.digests
        except Exception:self.invalid=True
        if self.invalid:raise RouteDenied('Local configuration changed; review again')
    async def call(self,verify,sid,name,arguments=None,*,handlers,consent,progress_callback=None):
        self._check_config()
        if sid not in self.routes:raise RouteDenied('Interactive route unavailable')
        route=self.routes[sid]
        if not route.permits(name):raise RouteDenied('Tool unavailable')
        if self.pending>=self.max_active:raise RouteBusy('Interactive gateway busy')
        self.pending+=1
        try:
            async with asyncio.timeout(route.timeout):
                async with self.slots[sid], self.security.request(verify) as h:
                    async def authorize(principal,server,action,key=None):
                        self._check_config();allowed=await self.security.authorize(principal,server,action,key);self._check_config();return allowed
                    async def auth():return await authorize(h,sid,'call',name)
                    executing=False
                    async def ask(method,params):
                        return executing and await consent(method,params) is True and executing
                    def scoped(handler):
                        async def invoke(params):
                            if not executing:raise RouteDenied('Originating tool is no longer running')
                            result=await handler(params)
                            if not executing:raise RouteDenied('Originating tool is no longer running')
                            return result
                        return invoke
                    if not isinstance(handlers,dict) or not all(callable(v) for v in handlers.values()):raise ValueError('Trusted callback handlers required')
                    bridge=CallbackBridge(authorize=auth,consent=ask,handlers={k:scoped(v) for k,v in handlers.items()},timeout=route.timeout)
                    class ScopedSession:
                        def __init__(self,s):self.s=s
                        def __getattr__(self,k):return getattr(self.s,k)
                        async def call_tool(self,*args,**kwargs):
                            nonlocal executing
                            executing=True
                            try:return await self.s.call_tool(*args,**kwargs)
                            finally:executing=False
                    @asynccontextmanager
                    async def connect():
                        async with self.factory(route.connect,bridge) as session:yield ScopedSession(session)
                    r=UniversalRouter([replace(route,connect=connect)],authorize)
                    return await r.call_tool(h,sid,name,arguments,progress_callback=progress_callback)
        finally:self.pending-=1
