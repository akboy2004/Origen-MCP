"""Local-only 2025-11-25 MCP JSON response transport candidate.
No listener, tunnel, SDK dependency or public deployment. Optional final-result SSE.
Run behind no proxy; OS must bind loopback and block outside access.
"""
import asyncio
from local_duplex import LocalDuplex, negotiated
import json
import re
import math
from assured_gateway import AssuredManagedSecurity
from unified_host import UnifiedHost
from universal_router import RouteDenied, RouteFailure, RouteBusy
from result_fidelity import unique_object
from local_session_registry import LocalSessions
from local_progress_sse import ProgressStream, progress_token

PROTOCOL = '2025-11-25'
LIST_FIELDS = {'tools/list':'tools','resources/list':'resources','resources/templates/list':'resourceTemplates','prompts/list':'prompts'}
PARAM_FIELDS = {'tools/call':({'name','arguments'},{'name'}),'resources/read':({'uri'},{'uri'}),'prompts/get':({'name','arguments'},{'name'})}
GROUPS = {'tools':{'tools/list','tools/call'},'resources':{'resources/list','resources/templates/list','resources/read'},'prompts':{'prompts/list','prompts/get'}}

def _constant(value):
    raise ValueError('Nonfinite JSON')

def _finite(value):
    number=float(value)
    if not math.isfinite(number):raise ValueError("Nonfinite JSON")
    return number

def _native(value):
    if hasattr(value,'model_dump'):
        return value.model_dump(mode='json',by_alias=True,exclude_none=True)
    if isinstance(value,list): return [_native(x) for x in value]
    if isinstance(value,dict): return value
    raise ValueError('Invalid native result')

class LoopbackMCP:
    def __init__(self,host,*,server_id,authority='127.0.0.1:8768',groups=frozenset({'tools'}),max_request=2*1024*1024,max_response=64*1024*1024, sessions=None, sse_results=False, stream_progress=False, duplex=None):
        if type(host) is not UnifiedHost or type(host.ordinary._security) is not AssuredManagedSecurity:
            raise ValueError('Assured unified host required')
        if server_id not in host.ordinary._router.routes: raise ValueError('Reviewed route required')
        m=re.fullmatch(r'127\.0\.0\.1:([0-9]{1,5})',authority)
        if not m or not 1<=int(m[1])<=65535: raise ValueError('Explicit IPv4 loopback authority required')
        if not isinstance(groups,frozenset) or not groups or not groups<=GROUPS.keys(): raise ValueError('Reviewed capabilities required')
        if type(max_request) is not int or not 1024<=max_request<=64*1024*1024 or type(max_response) is not int or not 1024<=max_response<=512*1024*1024: raise ValueError('Invalid byte budgets')
        self.host=host; self.security=host.ordinary._security; self.server_id=server_id
        self.authority=authority; self.groups=groups; self.max_request=max_request; self.max_response=max_response
        self.methods=set().union(*(GROUPS[g] for g in groups))
        if sessions is not None and type(sessions) is not LocalSessions: raise ValueError('Invalid session registry')
        self.sessions=sessions
        if type(sse_results) is not bool or (sse_results and sessions is None): raise ValueError('SSE results require explicit local session mode')
        self.sse_results=sse_results
        if type(stream_progress) is not bool or (stream_progress and not sse_results): raise ValueError('Progress requires SSE mode')
        self.stream_progress=stream_progress
        if duplex is not None and (type(duplex) is not LocalDuplex or duplex.interactions.host is not host or not sse_results):
            raise ValueError("Reviewed duplex policy requires same host and SSE")
        self.duplex=duplex
        self._operations={}
        self._progress_tokens=set()
        self._session_namespace=object()
        self._inflight=0
    async def __call__(self,scope,receive,send):
        if scope['type']!='http': raise RuntimeError('HTTP only; no lifespan or websocket handler')
        async def respond(status,obj=None,extra=(),encoded=None):
            raw=encoded if encoded is not None else (b'' if obj is None else json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8'))
            await send({'type':'http.response.start','status':status,'headers':[(b'cache-control',b'no-store'),(b'x-content-type-options',b'nosniff'),(b'content-length',str(len(raw)).encode())]+([(b'content-type',b'application/json')] if obj is not None else [])+list(extra)})
            await send({'type':'http.response.body','body':raw})
        async def err(code,message,id=None,status=400):
            await respond(status,{'jsonrpc':'2.0','id':id,'error':{'code':code,'message':message}})
        peer=scope.get('client')
        if not peer or peer[0]!='127.0.0.1' or scope.get('scheme')!='http': return await respond(403)
        if scope.get('path')!='/mcp' or scope.get('raw_path',b'/mcp')!=b'/mcp' or scope.get('query_string'): return await respond(404)
        headers={}
        for k,v in scope.get('headers',[]):
            k=k.lower()
            if k.startswith(b'x-forwarded-') or k in (b'forwarded',b'x-real-ip',b'last-event-id'): return await respond(400)
            if k in headers and k in (b'host',b'origin',b'authorization',b'content-type',b'accept',b'mcp-protocol-version',b'content-length',b'mcp-session-id'): return await respond(400)
            headers[k]=v
        if headers.get(b'host')!=self.authority.encode(): return await respond(403)
        if b'origin' in headers and headers[b'origin']!=('http://'+self.authority).encode(): return await respond(403)
        session_key=headers.get(b'mcp-session-id')
        if session_key is not None:
            if self.sessions is None or not re.fullmatch(rb'[A-Za-z0-9_-]{43}',session_key): return await respond(400)
            session_key=session_key.decode('ascii')
        verb=scope.get('method')
        allowed=b'POST, DELETE' if self.sessions is not None else b'POST'
        if verb!='POST' and not (verb=='DELETE' and self.sessions is not None): return await respond(405,extra=((b'allow',allowed),))
        if self._inflight>=16: return await respond(429)
        self._inflight+=1
        reserved=None
        progress_key=None
        stream=None
        response_started=False
        try:
            auth=headers.get(b'authorization',b'')
            try:
                if not auth.startswith(b'Bearer '): raise RouteDenied('Authorization required')
                token=auth[7:].decode('ascii')
                if self.host.ordinary._security is not self.security: raise RouteDenied('Security binding changed')
                self.host._check()
                verify=self.security.bind_token(token)
                async with self.security.request(verify) as handle:
                    entry=self.security._active[handle]
                    initial=entry.access
                    epoch=self.security._epoch
                    generation=self.security._generation[initial.identity]
                verify=self.security._pin_verified(entry,epoch)
            except (RouteDenied,UnicodeError): return await respond(401,extra=((b'www-authenticate',b'Bearer'),))
            binding=LocalSessions.binding(initial,epoch,generation)+(self._session_namespace,)
            session=None
            async def recheck():
                self.host._check()
                fresh=await self.security._verify(verify)
                self.host._check()
                if not self.security._valid(fresh) or self.security._generation.get(initial.identity)!=generation or self.security._epoch!=epoch or self.security.audit_failed or self.host.ordinary._security is not self.security:
                    raise RouteDenied('Request authorization changed')
                if session is not None: self.sessions.check(session,binding)
            if self.sessions is not None and session_key is not None:
                try: session=self.sessions.get(session_key,binding)
                except RouteDenied: return await respond(404)
            if verb=='DELETE':
                if session is None or headers.get(b'mcp-protocol-version')!=PROTOCOL.encode(): return await respond(400)
                if headers.get(b'content-length',b'0')!=b'0' or b'transfer-encoding' in headers: return await respond(400)
                try:
                    async with asyncio.timeout(15):
                        while True:
                            event=await receive()
                            if event.get('type')!='http.request' or event.get('body'): return await respond(400)
                            if not event.get('more_body'): break
                    await recheck()
                    self.sessions.close(session,binding)
                    for (owner,_),task in tuple(self._operations.items()):
                        if owner is session: task.cancel()
                    self.security._record("session_delete",initial.identity)
                except RouteDenied: return await respond(403)
                except TimeoutError: return await respond(408)
                return await respond(204)
            if headers.get(b'content-type',b'').split(b';',1)[0].strip().lower()!=b'application/json': return await respond(415)
            accept={x.strip().lower() for x in headers.get(b'accept',b'').split(b',')}
            if not {b'application/json',b'text/event-stream'}<=accept: return await respond(406)
            raw=bytearray()
            try:
                async with asyncio.timeout(15):
                    while True:
                        event=await receive()
                        if event['type']=='http.disconnect': return
                        if event['type']!='http.request': return await respond(400)
                        chunk=event.get('body',b'')
                        if len(raw)+len(chunk)>self.max_request: return await respond(413)
                        raw.extend(chunk)
                        if not event.get('more_body'):break
                request=json.loads(raw.decode('utf-8'),object_pairs_hook=unique_object,parse_constant=_constant,parse_float=_finite)
            except TimeoutError: return await respond(408)
            except (ValueError,UnicodeError,RecursionError): return await err(-32700,'Invalid JSON')
            if (self.duplex is not None and session is not None and session.ready and
                    type(request) is dict and request.get('jsonrpc')=='2.0' and 'method' not in request):
                if headers.get(b'mcp-protocol-version')!=PROTOCOL.encode() or len(raw)>1024*1024:
                    return await respond(400)
                try: await recheck()
                except RouteDenied: return await respond(403)
                if not self.duplex.resolve(session,request): return await respond(400)
                self.security._record("callback_reply", initial.identity)
                return await respond(202)
            if type(request) is not dict or request.get('jsonrpc')!='2.0' or set(request)-{'jsonrpc','id','method','params'} or type(request.get('method')) is not str: return await err(-32600,'Invalid request')
            rid=request.get('id'); has_id='id' in request; method=request['method']; params=request.get('params',{})
            if has_id and (type(rid) not in (str,int) or (isinstance(rid,str) and len(rid)>1024)): return await err(-32600,'Invalid request ID')
            if type(params) is not dict: return await err(-32602,'Invalid params',rid)
            if method!='initialize' and headers.get(b'mcp-protocol-version')!=PROTOCOL.encode(): return await err(-32600,'Unsupported or missing protocol version',rid)
            if self.sessions is not None:
                if method=='initialize':
                    if session_key is not None: return await err(-32600,'Initialize requires a new session',rid)
                elif session is None: return await err(-32600,'Session required',rid)
            if method=='notifications/initialized' and not has_id and not params:
                if session is not None:
                    try:
                        await recheck()
                        if session.ready: return await err(-32600,'Session already initialized')
                        session.ready=True
                    except RouteDenied: return await respond(403)
                return await respond(202)
            if method=='notifications/cancelled' and not has_id and session is not None and session.ready:
                target=params.get('requestId')
                if (set(params)-{'requestId','reason'} or type(target) not in (int,str)
                        or type(params.get('reason','')) is not str or len(params.get('reason',''))>1024):
                    return await respond(400)
                try: await recheck()
                except RouteDenied: return await respond(403)
                task=self._operations.get((session,target))
                if task is not None:
                    task.cancel()
                    self.security._record("client_cancel",initial.identity)
                return await respond(202)
            if not has_id: return await err(-32600,'Unsupported notification')
            try:
                if session is not None:
                    await recheck()
                    self.sessions.reserve(session,binding,rid)
                    reserved=(session,rid)
                if method=='initialize':
                    if set(params)-{'protocolVersion','capabilities','clientInfo'} or params.get('protocolVersion')!=PROTOCOL or type(params.get('clientInfo')) is not dict or type(params.get('capabilities')) is not dict: return await err(-32602,'Unsupported initialize params',rid)
                    result={'protocolVersion':PROTOCOL,'capabilities':{g:{} for g in sorted(self.groups)},'serverInfo':{'name':'Origen local staging','version':'51'}}
                elif method=='ping' and not params: result={}
                elif method in self.methods:
                    if method in LIST_FIELDS:
                        if params: return await err(-32602,'Pagination handled by gateway; unexpected params',rid)
                    else:
                        allowed,required=PARAM_FIELDS[method]
                        if self.stream_progress and method=='tools/call' and '_meta' in params:
                            params=dict(params)
                            try: token_value=progress_token(params.pop('_meta'))
                            except ValueError: return await err(-32602,'Invalid progress metadata',rid)
                            key=(session.key,type(token_value),token_value)
                            if key in self._progress_tokens: return await err(-32602,'Progress token already in use',rid)
                            self._progress_tokens.add(key);progress_key=key
                            stream=ProgressStream(token_value,send,recheck)
                        if set(params)-allowed or not required<=params.keys(): return await err(-32602,'Unsupported params or callback metadata',rid)
                        if any(type(params[k]) is not str for k in required) or ('arguments' in params and type(params['arguments']) is not dict): return await err(-32602,'Invalid params',rid)
                    interactive=(self.duplex is not None and method=='tools/call'
                                 and (self.server_id,params['name']) in self.duplex.interactions.policies)
                    if interactive and stream is None:
                        stream=ProgressStream(None,send,recheck)
                    if session is not None and len(self._operations)>=12:
                        raise RouteBusy('Reserve capacity for control messages')
                    async def dispatch():
                        await recheck()
                        if interactive:
                            return await self.duplex.call(session,stream,verify,self.server_id,params,recheck)
                        return await self.host.dispatch(verify,method,{'server_id':self.server_id,**params},
                                                        progress_callback=stream.progress if stream else None)
                    try:
                        if session is None:
                            result=_native(await dispatch())
                        else:
                            task=asyncio.create_task(dispatch())
                            self._operations[reserved]=task
                            try:
                                result=_native(await task)
                                if task.cancelling(): raise asyncio.CancelledError()
                            except asyncio.CancelledError:
                                if asyncio.current_task().cancelling(): raise
                                if stream and stream.started: return await stream.abort()
                                self.sessions.check(session,binding)
                                return await respond(204)
                            finally:
                                self._operations.pop(reserved,None)
                    finally:
                        if stream: stream.accepting=False
                    if method in LIST_FIELDS: result={LIST_FIELDS[method]:result}
                    if type(result) is not dict: raise ValueError('Invalid result')
                else: return await err(-32601,'Method unavailable in local JSON profile',rid,status=200)
                envelope={'jsonrpc':'2.0','id':rid,'result':result}
                # Bound complete output, never return partial or silently compressed content.
                encoded=json.dumps(envelope,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
                if len(encoded)>self.max_response:
                    if stream and stream.started:
                        await stream.finish(json.dumps({'jsonrpc':'2.0','id':rid,'error':{'code':-32000,'message':'Complete result exceeds configured limit; no truncation'}},separators=(',',':')).encode());return
                    return await err(-32000,'Complete result exceeds configured limit; no truncation',rid,status=200)
                await recheck()
                extra=()
                if self.sessions is not None and method=='initialize':
                    created=self.sessions.create(binding)
                    created.negotiated=negotiated(params["capabilities"])
                    extra=((b'mcp-session-id',created.key.encode('ascii')),)
                if stream:
                    await stream.finish(encoded);return
                if self.sse_results and method != 'initialize':
                    # One complete JSON-RPC message; no event IDs, replay or early data.
                    # JSON encoding escapes literal CR/LF in strings.
                    if b'\r' in encoded or b'\n' in encoded: raise ValueError('Invalid SSE frame')
                    response_started=True
                    await send({'type':'http.response.start','status':200,'headers':[(b'cache-control',b'no-store'),(b'x-content-type-options',b'nosniff'),(b'content-type',b'text/event-stream; charset=utf-8')]})
                    # The header send may yield; check again before disclosing result.
                    try: await recheck()
                    except Exception:
                        await send({'type':'http.response.body','body':b'', 'more_body':False})
                        return
                    await send({'type':'http.response.body','body':b'event: message\ndata: '+encoded+b'\n\n','more_body':False})
                    return
                return await respond(200,envelope,extra=extra,encoded=encoded)
            except RouteDenied:
                if stream and stream.started:
                    await stream.abort();return
                if response_started: raise
                return await err(-32001,'Access denied or revoked',rid,status=403)
            except RouteBusy:
                if stream and stream.started:
                    await stream.abort();return
                if response_started: raise
                return await err(-32000,'Gateway busy',rid,status=429)
            except (RouteFailure,ValueError,TypeError,OverflowError,RecursionError):
                if stream and stream.started:
                    await stream.abort();return
                if response_started: raise
                return await err(-32000,'Operation unavailable; inspect local diagnostics',rid,status=200)
            except Exception:
                if stream and stream.started:
                    await stream.abort();return
                if response_started: raise
                return await err(-32603,'Internal operation error',rid,status=200)
        finally:
            if stream: stream.accepting=False
            if progress_key is not None: self._progress_tokens.discard(progress_key)
            if reserved is not None: self.sessions.release(*reserved)
            self._inflight-=1
