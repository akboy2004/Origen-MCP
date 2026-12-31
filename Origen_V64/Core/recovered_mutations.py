"""Opt-in recovery registry with write-ahead mutation records.
Trusted host API, not a wire protocol. No replay after ambiguous outcomes.
"""
import asyncio, hmac
from task_recovery import TaskRecovery
from protocol_extensions import VERSION,TASK_EXTENSION,TERMINAL,_snapshot,_identifier
from universal_router import RouteDenied,RouteFailure,RouteBusy,_field,_json_bytes

class MutableRecovery(TaskRecovery):
    # All task mutations MUST use this registry once a task is registered.
    # Do not mix with direct live-scope updates, other gateways or processes.
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._mutation_lock=asyncio.Lock()

    async def remember(self,scope):
        await scope._check()
        if scope.sent or scope.terminal:
            raise RouteDenied('Register before task mutations')
        return await super().remember(scope)

    async def mutate(self,verify,handle,*,protocol,extensions,dispatch,action,responses=None):
        async with self._mutation_lock:
            return await self._mutate(verify,handle,protocol=protocol,extensions=extensions,dispatch=dispatch,action=action,responses=responses)

    async def _mutate(self,verify,handle,*,protocol,extensions,dispatch,action,responses):
        if protocol!=VERSION or TASK_EXTENSION not in extensions or not callable(dispatch):
            raise RouteDenied('Recovery unavailable')
        if action not in ('update','cancel') or (action=='cancel' and responses is not None):
            raise RouteDenied('Unsupported mutation')
        values=_snapshot(responses,self.g.route.max_argument_bytes) if action=='update' else None
        if action=='update' and (not values or not all(_identifier(k) for k in values)):
            raise RouteDenied('Invalid task inputs')
        rec=self._read(handle)
        if not self.g.route.permits(rec['tool']): raise RouteDenied('Recovery unavailable')
        def owner_check(access):
            return hmac.compare_digest(self._owner(access.identity),rec['owner'])
        # Check the owner on the actual admitted request before connecting.
        # The security request itself pins the identity and credential throughout.
        async with self.g._scope(verify,'call',rec['tool'],owner_check=owner_check) as (h,s):
            self._read(handle)
            state=await dispatch(s,'tasks/get',{'taskId':rec['upstream_task']})
            _json_bytes(state,self.g.route.max_result_bytes)
            await self.g._check(h,'call',rec['tool'])
            if _field(state,'taskId','task_id')!=rec['upstream_task'] or _field(state,'resultType','result_type')!='complete':
                raise RouteFailure('Invalid task response')
            status=_field(state,'status')
            if status not in TERMINAL|{'working','input_required'}: raise RouteFailure('Invalid task state')
            if status in TERMINAL: raise RouteDenied('Task already terminal')
            if action=='update':
                pending=_field(state,'inputRequests','input_requests',default={})
                if status!='input_required' or not isinstance(pending,dict) or not set(values)<=set(pending):
                    raise RouteDenied('Task inputs unavailable')
                keys=['input:'+hmac.digest(self.owner_key,k.encode(),'sha256').hex() for k in values]
                extra={'inputResponses':values}
            else:
                keys=['cancel'];extra={}
            # No await between reread, duplicate check and atomic durable commit.
            rec=self._read(handle)
            journal=rec.setdefault('mutations',{})
            if 'cancel' in journal or any(k in journal for k in keys):
                raise RouteDenied('Mutation already attempted; poll or reconcile manually')
            if len(journal)+len(keys)>256: raise RouteBusy('Mutation journal full')
            for k in keys: journal[k]='attempted_unknown'
            self._write(rec)
            result=await dispatch(s,'tasks/'+action,{'taskId':rec['upstream_task'],**extra})
            _json_bytes(result,self.g.route.max_result_bytes)
            await self.g._check(h,'call',rec['tool'])
            rec=self._read(handle)
            for k in keys: rec['mutations'][k]='response_received'
            self._write(rec)
            return result
