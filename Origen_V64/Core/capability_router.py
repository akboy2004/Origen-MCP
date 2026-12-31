"""V9 opt-in capability routing, same-task scoped sessions, no implicit permissions.
Trusted host only. Never expose the session object or authorization callback as a tool.
"""
from __future__ import annotations
import asyncio
import json
import inspect
from contextlib import asynccontextmanager
from dataclasses import dataclass
from types import MappingProxyType
from universal_router import UniversalRouter, RouteDenied, RouteFailure, _field, _json_bytes

@dataclass(frozen=True)
class CapabilityGrants:
    resources: frozenset[str] = frozenset()
    templates: frozenset[str] = frozenset()
    prompts: frozenset[str] = frozenset()
    all_resources: bool = False
    all_templates: bool = False
    all_prompts: bool = False
    def __post_init__(self):
        for group in (self.resources,self.templates,self.prompts):
            if not isinstance(group,frozenset) or any(not isinstance(x,str) or not x or len(x)>8192 for x in group):
                raise ValueError('Invalid immutable capability grants')
        if any(type(x) is not bool for x in (self.all_resources,self.all_templates,self.all_prompts)):
            raise ValueError('Invalid capability grant flag')
    def permits(self,kind,key):
        return getattr(self,'all_'+kind) or key in getattr(self,kind)
    def enabled(self,kind):
        return getattr(self,'all_'+kind) or bool(getattr(self,kind))

class CapabilityRouter(UniversalRouter):
    def __init__(self,routes,authorize,*,grants=None,**kwargs):
        super().__init__(routes,authorize,**kwargs)
        grants=dict(grants or {})
        if any(k not in self.routes or not isinstance(v,CapabilityGrants) for k,v in grants.items()):
            raise ValueError('Invalid capability grants')
        self.grants=MappingProxyType(grants)
    @asynccontextmanager
    async def workflow(self,principal,server_id):
        """Reuse one initialized upstream session within a bounded host request.
        Not a cross-request pool; same-task access only; route timeout covers scope.
        """
        route=self._route(server_id)
        async with self._session(principal,route,'connect') as session:
            handle=_Workflow(self,principal,route,session,self.grants.get(server_id,CapabilityGrants()))
            try: yield handle
            finally: handle._active=False
    async def list_resources(self,principal,server_id):
        async with self.workflow(principal,server_id) as w: return await w.list_resources()
    async def list_resource_templates(self,principal,server_id):
        async with self.workflow(principal,server_id) as w: return await w.list_resource_templates()
    async def read_resource(self,principal,server_id,uri):
        async with self.workflow(principal,server_id) as w: return await w.read_resource(uri)
    async def list_prompts(self,principal,server_id):
        async with self.workflow(principal,server_id) as w: return await w.list_prompts()
    async def get_prompt(self,principal,server_id,name,arguments=None):
        async with self.workflow(principal,server_id) as w: return await w.get_prompt(name,arguments)

class _Workflow:
    def __init__(self,router,principal,route,session,grants):
        self._router=router; self._principal=principal; self._route=route; self._session=session; self._grants=grants
        self._task=asyncio.current_task(); self._active=True
    def _local(self):
        if not self._active or asyncio.current_task() is not self._task:
            raise RouteDenied('Workflow unavailable outside its owning task and scope')
    async def _check(self,action,key=None):
        self._local()
        await self._router._check(self._principal,self._route.server_id,'connect')
        await self._router._check(self._principal,self._route.server_id,action,key)
    def _permit(self,kind,key):
        if not isinstance(key,str) or not key or len(key)>8192 or not self._grants.permits(kind,key):
            raise RouteDenied('Capability unavailable')
    async def _list(self,kind,method,field_names,key_names,action):
        self._local()
        if not self._grants.enabled(kind): raise RouteDenied('Capability unavailable')
        await self._check('list_'+kind)
        fn=getattr(self._session,method,None)
        if not callable(fn): raise RouteFailure('Upstream capability unavailable')
        cursor=None; seen=set(); keys=set(); results=[]; size=0
        for _ in range(self._route.max_pages):
            await self._check('list_'+kind)
            page=await fn(**({} if cursor is None else {'cursor':cursor}))
            size+=_json_bytes(page,self._route.max_result_bytes)
            if size>self._route.max_result_bytes: raise RouteFailure('Discovery exceeds configured budget')
            items=_field(page,*field_names)
            if not isinstance(items,(list,tuple)): raise RouteFailure('Invalid capability listing')
            for item in items:
                key=_field(item,*key_names)
                # SDK resource identifiers may be typed URL objects. Only use their
                # string form for policy lookup; original objects are returned intact.
                if key is None: raise RouteFailure('Invalid capability identifier')
                if not isinstance(key,str):
                    if kind=='prompts' or not hasattr(key,'scheme'): raise RouteFailure('Invalid capability identifier')
                    key=str(key)
                if not key or len(key)>8192 or key in keys: raise RouteFailure('Invalid or duplicate capability identifier')
                keys.add(key)
                if len(keys)>self._route.max_tools: raise RouteFailure('Discovery exceeds configured budget')
                if self._grants.permits(kind,key):
                    try: await self._check(action,key)
                    except RouteDenied: continue
                    results.append(item)
            cursor=_field(page,'nextCursor','next_cursor')
            if cursor is None:
                await self._check('list_'+kind)
                # Revocation during pagination must not release an earlier item.
                final=[]
                for item in results:
                    try: await self._check(action,str(_field(item,*key_names)))
                    except RouteDenied: continue
                    final.append(item)
                return final
            if not isinstance(cursor,str) or not cursor or len(cursor)>8192 or cursor in seen: raise RouteFailure('Invalid capability pagination')
            seen.add(cursor)
        raise RouteFailure('Capability pagination exceeds configured budget')
    async def capabilities(self):
        await self._check('capabilities')
        getter=getattr(self._session,'get_server_capabilities',None)
        result=getter() if callable(getter) else getattr(self._session,'server_capabilities',None)
        if inspect.isawaitable(result): result=await result
        _json_bytes(result,self._route.max_result_bytes)
        await self._check('capabilities')
        return result
    async def list_resources(self):
        return await self._list('resources','list_resources',('resources',),('uri',),'read_resource')
    async def list_resource_templates(self):
        # A template grant permits discovery only, never arbitrary expanded URIs.
        return await self._list('templates','list_resource_templates',('resourceTemplates','resource_templates'),('uriTemplate','uri_template'),'discover_template')
    async def list_prompts(self):
        return await self._list('prompts','list_prompts',('prompts',),('name',),'get_prompt')
    async def read_resource(self,uri):
        self._local(); self._permit('resources',uri)
        await self._check('read_resource',uri)
        fn=getattr(self._session,'read_resource',None)
        if not callable(fn): raise RouteFailure('Upstream capability unavailable')
        # URI is an opaque MCP identifier, never fetched by this gateway.
        result=await fn(uri)
        _json_bytes(result,self._route.max_result_bytes)
        await self._check('read_resource',uri)
        return result
    async def get_prompt(self,name,arguments=None):
        self._local(); self._permit('prompts',name)
        args={} if arguments is None else arguments
        if not isinstance(args,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in args.items()):
            raise RouteFailure('Prompt arguments must be string pairs')
        _json_bytes(args,self._route.max_argument_bytes)
        args=dict(args)
        await self._check('get_prompt',name)
        fn=getattr(self._session,'get_prompt',None)
        if not callable(fn): raise RouteFailure('Upstream capability unavailable')
        result=await fn(name,arguments=args)
        _json_bytes(result,self._route.max_result_bytes)
        await self._check('get_prompt',name)
        return result
    async def list_tools(self):
        await self._check('discover')
        available=await self._router._discover(self._session,self._route)
        permitted=[]
        for name,item in available.items():
            if self._route.permits(name):
                try: await self._check('call',name)
                except RouteDenied: continue
                permitted.append(item)
        await self._check('discover')
        final=[]
        for item in permitted:
            try: await self._check('call',_field(item,'name'))
            except RouteDenied: continue
            final.append(item)
        return final
    async def call_tool(self,name,arguments=None,*,progress_callback=None):
        self._local()
        if not isinstance(name,str) or not name or len(name)>1024 or not self._route.permits(name): raise RouteDenied('Tool unavailable')
        args={} if arguments is None else arguments
        if not isinstance(args,dict): raise RouteFailure('Tool arguments must be a JSON object')
        _json_bytes(args,self._route.max_argument_bytes)
        args=json.loads(json.dumps(args,ensure_ascii=False,allow_nan=False))
        await self._check('call',name)
        available=await self._router._discover(self._session,self._route)
        if name not in available: raise RouteDenied('Tool unavailable')
        await self._check('call',name)
        kwargs={'arguments':args}
        running=True
        if progress_callback is not None:
            async def relay(*a,**kw):
                # SDK may dispatch callback in a separate task. The callback is
                # bound to this call, not exposed as a reusable workflow handle.
                if not self._active or not running: raise RouteDenied('Workflow unavailable')
                await self._router._check(self._principal,self._route.server_id,'connect')
                await self._router._check(self._principal,self._route.server_id,'call',name)
                if not self._active or not running: raise RouteDenied("Workflow unavailable")
                await progress_callback(*a,**kw)
            kwargs['progress_callback']=relay
        try: result=await self._session.call_tool(name,**kwargs)
        finally: running=False
        _json_bytes(result,self._route.max_result_bytes)
        await self._check('call',name)
        return result
