"""Single trusted-host composition point, not a public server or SDK listener.
Verifiers, callbacks, dispatchers and registries are supplied by local host code.
"""
from integrated_gateway import IntegratedGateway
from interactive_gateway import InteractiveGateway
from protocol_extensions import ExtensionGateway
from recovered_mutations import MutableRecovery
from apps_resource_bridge import read_app
from universal_router import RouteDenied

class UnifiedHost:
    def __init__(self,ordinary,*,interactive=None,extensions=None,recovery=None):
        if not isinstance(ordinary,IntegratedGateway): raise ValueError('Reviewed ordinary gateway required')
        security=ordinary._security
        if interactive is not None and (not isinstance(interactive,InteractiveGateway) or interactive.security is not security):
            raise ValueError('Shared authorization required')
        self.extensions=dict(extensions or {}); self.recovery=dict(recovery or {})
        for sid,g in self.extensions.items():
            if not isinstance(g,ExtensionGateway) or g.security is not security or g.route.server_id!=sid:
                raise ValueError('Shared authorization and exact route required')
        for sid,r in self.recovery.items():
            if not isinstance(r,MutableRecovery) or r.g is not self.extensions.get(sid):
                raise ValueError('Recovery registry must match reviewed extension')
        self.ordinary=ordinary;self.interactive=interactive;self.closed=False
    def _check(self):
        if self.closed: raise RouteDenied('Host closed')
        self.ordinary._check_review()
    async def dispatch(self,verify,method,params=None,*,progress_callback=None):
        self._check()
        return await self.ordinary.dispatch(verify,method,params,progress_callback=progress_callback)
    async def interactive_call(self,verify,sid,name,args,*,handlers,consent,progress_callback=None):
        self._check()
        if self.interactive is None: raise RouteDenied('Interactive gateway unavailable')
        out=await self.interactive.call(verify,sid,name,args,handlers=handlers,consent=consent,progress_callback=progress_callback)
        self._check();return out
    async def app(self,verify,sid,name,*,negotiated_mime_types):
        self._check()
        return await read_app(self,verify,sid,name,negotiated_mime_types=negotiated_mime_types)
    def _extension(self,sid):
        self._check()
        if sid not in self.extensions: raise RouteDenied('Extension unavailable')
        return self.extensions[sid]
    async def start_task(self,verify,sid,name,args,*,protocol,extensions,dispatch):
        g=self._extension(sid)
        registry=self._registry(sid) # refuse before starting a task without a recovery registry
        # Always return initial native result separately from optional local handle.
        async with g.tool_task(verify,name,args,protocol=protocol,extensions=extensions,dispatch=dispatch) as scope:
            self._check()
            handle=None
            if scope.task_id is not None:
                handle=await registry.remember(scope)
            return scope.initial,handle
    def _registry(self,sid):
        self._extension(sid)
        if sid not in self.recovery: raise RouteDenied('Recovery unavailable')
        return self.recovery[sid]
    async def poll(self,verify,sid,handle,**negotiated):
        result=await self._registry(sid).poll(verify,handle,**negotiated)
        self._check();return result
    async def mutate(self,verify,sid,handle,**negotiated):
        result=await self._registry(sid).mutate(verify,handle,**negotiated)
        self._check();return result
    async def watch(self,verify,sid,uri,*,protocol,deliver,event_uri):
        async def guarded(event):
            self._check();await deliver(event);self._check()
        await self._extension(sid).watch_resource(verify,uri,protocol=protocol,deliver=guarded,event_uri=event_uri)
    async def close(self):
        self.closed=True
        # Trusted host must drain active operations before close.
        try: await self.ordinary.close()
        finally:
            for r in self.recovery.values():r.close()
