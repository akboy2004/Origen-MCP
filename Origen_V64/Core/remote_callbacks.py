"""V24 trusted-host callback connector. One upstream connection per originating
request; no callback pooling or client-supplied URLs/executables. Host must wire
its authenticated MCP session and interactive consent. No public listener.
"""
from __future__ import annotations
import asyncio, math, os
from contextlib import asynccontextmanager
from sdk_transports import StdioConnector, HttpConnector, guarded_http_factory, _sdk_version
from universal_router import RouteDenied

METHODS = {'sampling/createMessage':'sampling_callback', 'elicitation/create':'elicitation_callback', 'roots/list':'list_roots_callback'}

class CallbackBridge:
    def __init__(self, *, authorize, consent, handlers, timeout=120, max_pending=4):
        if not callable(authorize) or not callable(consent) or not isinstance(handlers,dict) or set(handlers)-METHODS.keys() or not all(callable(v) for v in handlers.values()): raise ValueError('Trusted host callbacks required')
        if type(timeout) not in (float,int) or not math.isfinite(timeout) or not 1<=timeout<=3600 or type(max_pending) is not int or not 1<=max_pending<=32: raise ValueError('Invalid callback budget')
        self._authorize=authorize; self._consent=consent; self._handlers=dict(handlers)
        self._timeout=timeout; self._max=max_pending; self._pending=0; self._active=False; self._used=False
    @asynccontextmanager
    async def request(self):
        if self._used: raise RouteDenied('Callback bridge is single-use')
        self._used=True
        if await self._authorize() is not True: raise RouteDenied('Authorization required')
        self._active=True
        try: yield self
        finally: self._active=False
    async def _check(self):
        if not self._active or await self._authorize() is not True or not self._active: raise RouteDenied('Callback authorization expired')
    async def invoke(self,method,params=None):
        if method not in self._handlers or not self._active or self._pending>=self._max: raise RouteDenied('Callback not available')
        self._pending+=1
        try:
            async with asyncio.timeout(self._timeout):
                await self._check()
                # The trusted host must display actual requested content and decide consent.
                if await self._consent(method,params) is not True: raise RouteDenied('Callback not approved')
                await self._check()
                result=await self._handlers[method](params)
                await self._check()
                return result # exact typed result, including denial/error from client
        finally: self._pending-=1
    def sdk_kwargs(self,error_factory):
        """Only negotiated host capabilities are advertised. SDK errors are typed."""
        if not self._active: raise RouteDenied('Inactive request')
        def adapt(method):
            async def callback(context,params=None):
                try: return await self.invoke(method,params)
                except Exception: return error_factory(code=-32603,message='Origen callback unavailable or not approved')
            return callback
        return {METHODS[m]:adapt(m) for m in self._handlers}

@asynccontextmanager
async def v1_callback_connection(connector, bridge):
    """Opt-in connector for reviewed SDK v1. A host must keep this connection
    within a single originating request and supply real callback handlers.
    Do not insert into a shared connection pool. No SDK downgrade/install.
    """
    _sdk_version()
    from mcp import ClientSession, StdioServerParameters
    from mcp.types import ErrorData
    if type(connector) not in (StdioConnector,HttpConnector) or type(bridge) is not CallbackBridge: raise ValueError('Reviewed connector required')
    async with bridge.request():
        kwargs=bridge.sdk_kwargs(ErrorData)
        if isinstance(connector,StdioConnector):
            from mcp.client.stdio import stdio_client
            p=StdioServerParameters(command=connector.executable(),args=list(connector.args),cwd=connector.cwd,env=dict(connector.env))
            with open(os.devnull,'w',encoding='utf-8') as err:
                async with stdio_client(p,errlog=err) as (read,write):
                    async with ClientSession(read,write,**kwargs) as session:
                        await session.initialize(); yield session
        else:
            factory=guarded_http_factory(connector.url)
            if connector.transport=='streamable-http':
                from mcp.client.streamable_http import streamablehttp_client
                cm=streamablehttp_client(connector.url,headers=dict(connector.headers),httpx_client_factory=factory)
            else:
                from mcp.client.sse import sse_client
                cm=sse_client(connector.url,headers=dict(connector.headers),httpx_client_factory=factory)
            async with cm as streams:
                async with ClientSession(streams[0],streams[1],**kwargs) as session:
                    await session.initialize(); yield session
