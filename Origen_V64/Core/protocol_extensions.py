"""V28: trusted-host scoped 2026 task and resource subscription bridges.
Not a public listener. Host supplies negotiated raw task dispatch, and an SDK
connector for the exact locally reviewed route. No arbitrary task IDs accepted.
"""
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
import asyncio
import json
from gateway_security import GatewaySecurity
from mcp_manager import build_routes, read_json
from universal_router import UniversalRouter, RouteDenied, RouteFailure, RouteBusy, _field, _json_bytes
from sdk_v2_candidate import v2_connection

VERSION = '2026-07-28'
TASK_EXTENSION = 'io.modelcontextprotocol/tasks'
TERMINAL = frozenset({'completed', 'failed', 'cancelled'})

def _snapshot(value, limit):
    if not isinstance(value, dict):
        raise RouteFailure('Expected JSON object')
    _json_bytes(value, limit)
    return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))

def _identifier(value):
    return isinstance(value,str) and 0 < len(value) <= 8192 and not any(ord(c)<32 or ord(c)==127 for c in value)

class ExtensionGateway:
    """Separate, locally opted-in route; no changes to existing SDK or gateway.
    A scope uses one upstream session. No credentials or session objects sent to clients.
    """
    def __init__(self, security, config, state, *, only, connector=v2_connection, env=None, max_active=4):
        if not isinstance(security, GatewaySecurity) or not _identifier(only) or not callable(connector) or type(max_active) is not int or not 1 <= max_active <= 64:
            raise ValueError('Explicit reviewed host configuration required')
        self.security=security; self.paths=(Path(config),Path(state)/'approved.json')
        self.digests=self._digest(); self.invalid=False
        routes,grants,_=build_routes(config,state,only=only,env=env)
        if len(routes)!=1 or self._digest()!=self.digests: raise RouteDenied('Review changed')
        self.route=routes[0]; self.grants=grants[only]; self.connector=connector
        self.max_active=max_active; self.pending=0; self.slots=asyncio.Semaphore(self.route.concurrency)
    def _digest(self): return tuple(read_json(p)[1] for p in self.paths)
    def _review(self):
        try: self.invalid=self.invalid or self._digest()!=self.digests
        except Exception: self.invalid=True
        if self.invalid: raise RouteDenied('Review changed; reopen gateway')
    async def _check(self,h,action,key=None):
        self._review()
        if await self.security.authorize(h,self.route.server_id,'connect') is not True or await self.security.authorize(h,self.route.server_id,action,key) is not True:
            raise RouteDenied('Authorization required')
        self._review()
    @asynccontextmanager
    async def _scope(self,verify,action,key,*,owner_check=None):
        self._review()
        if self.pending>=self.max_active: raise RouteBusy('Extension gateway busy')
        self.pending+=1
        try:
            async with asyncio.timeout(self.route.timeout):
                async with self.slots,self.security.request(verify) as h:
                    if owner_check is not None and owner_check(self.security._active[h].access) is not True:
                        raise RouteDenied('Recovery unavailable')
                    await self._check(h,action,key)
                    async with self.connector(self.route.connect) as session:
                        await self._check(h,action,key)
                        yield h,session
        finally: self.pending-=1
    async def watch_resource(self,verify,uri,*,protocol,deliver,event_uri):
        """Open a 2026 subscription; host supplies a trusted typed-event classifier.
        Exact URIs only; no prefix grants or arbitrary URI dereference. SDK may coalesce
        identical events. Disconnect means refetch; no claim of replay.
        """
        if protocol!=VERSION or not _identifier(uri) or not self.grants.permits('resources',uri): raise RouteDenied('Subscription unavailable')
        if not callable(deliver) or not callable(event_uri): raise ValueError('Trusted host callbacks required')
        async with self._scope(verify,'read_resource',uri) as (h,s):
            async with s.listen(resource_subscriptions=[uri]) as stream:
                await self._check(h,'read_resource',uri)
                for_uri=getattr(getattr(stream,'honored',None),'resource_subscriptions',None)
                if for_uri is None or uri not in for_uri: raise RouteFailure('Upstream did not acknowledge subscription')
                async for event in stream:
                    await self._check(h,'read_resource',uri)
                    if event_uri(event)!=uri: continue
                    # SDK event objects are typed; only forward classified, exact authorized events.
                    await deliver(event)
                    await self._check(h,'read_resource',uri)
    @asynccontextmanager
    async def tool_task(self,verify,name,arguments,*,protocol,extensions,dispatch):
        """Host-provided raw dispatcher must bind negotiated framing and transport headers.
        No task handle accepted from an untrusted caller; start only an approved tool.
        Normal complete results are returned unmodified via scope.initial.
        """
        if protocol!=VERSION or TASK_EXTENSION not in extensions or not _identifier(name) or not self.route.permits(name): raise RouteDenied('Task extension unavailable')
        if not callable(dispatch): raise ValueError('Trusted task dispatcher required')
        args=_snapshot({} if arguments is None else arguments,self.route.max_argument_bytes)
        async with self._scope(verify,'call',name) as (h,s):
            # Discover via the existing bounded router implementation on this session.
            discovered=await UniversalRouter([self.route],lambda *_:False)._discover(s,self.route)
            if name not in discovered: raise RouteDenied('Tool unavailable')
            await self._check(h,'call',name)
            out=await dispatch(s,'tools/call',{'name':name,'arguments':args})
            _json_bytes(out,self.route.max_result_bytes)
            await self._check(h,'call',name)
            scope=_TaskScope(self,h,s,name,dispatch,out)
            try: yield scope
            finally: scope.active=False

class _TaskScope:
    def __init__(self,g,h,s,name,dispatch,initial):
        self.g=g; self.h=h; self.s=s; self.name=name; self.dispatch=dispatch; self.initial=initial
        self.active=True; self.owner=asyncio.current_task(); self.task_id=None; self.pending_keys=set(); self.sent=set(); self.terminal=False
        if _field(initial,'resultType','result_type')=='task':
            taskid=_field(initial,'taskId','task_id')
            if not _identifier(taskid): raise RouteFailure('Invalid task identifier')
            self.task_id=taskid
    async def _check(self):
        if not self.active or asyncio.current_task() is not self.owner or self.task_id is None: raise RouteDenied('Task scope unavailable')
        await self.g._check(self.h,'call',self.name)
    async def _call(self,method,extra=None):
        await self._check()
        result=await self.dispatch(self.s,method,{'taskId':self.task_id,**(extra or {})})
        _json_bytes(result,self.g.route.max_result_bytes)
        await self._check()
        return result
    async def get(self):
        out=await self._call('tasks/get')
        if _field(out,'taskId','task_id')!=self.task_id or _field(out,'resultType','result_type')!='complete': raise RouteFailure('Invalid task response')
        status=_field(out,'status')
        if status not in TERMINAL|{'working','input_required'}: raise RouteFailure('Invalid task state')
        self.terminal=status in TERMINAL
        pending=_field(out,'inputRequests','input_requests',default={}) if status=='input_required' else {}
        if not isinstance(pending,dict) or not all(_identifier(k) for k in pending): raise RouteFailure('Invalid task input requests')
        self.pending_keys=set(pending)-self.sent
        return out
    async def update(self,responses):
        await self._check()
        responses=_snapshot(responses,self.g.route.max_argument_bytes)
        if self.terminal or not responses or not set(responses)<=self.pending_keys: raise RouteDenied('Task inputs unavailable or already sent')
        # Even on uncertain failure do not resend automatically; host must reconcile.
        self.sent.update(responses); self.pending_keys.difference_update(responses)
        return await self._call('tasks/update',{'inputResponses':responses})
    async def cancel(self):
        await self._check()
        if self.terminal: raise RouteDenied('Task already terminal')
        # Acknowledgement is not proof of cancellation; caller must poll status.
        return await self._call('tasks/cancel')

def sdk2_resource_uri(event):
    """Only the SDK's actual ResourceUpdated class is accepted."""
    from mcp.client.subscriptions import ResourceUpdated
    return str(event.uri) if isinstance(event,ResourceUpdated) else None
