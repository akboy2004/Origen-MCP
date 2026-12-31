"""Opt-in trusted local client failover for *new* sessions, never tool replay.
Uses reviewed endpoints, separate provider verifiers and a fresh login callback.
No tunnel provisioning, credential storage, public activation or ChatGPT changes.
"""
import asyncio
import time
from contextlib import asynccontextmanager
from types import MappingProxyType
from secure_connectivity import ConnectivityMonitor
from oauth_access_verifier import JWTAccessVerifier
from oauth_introspection import IntrospectionVerifier
from auth_assurance import AssurancePolicy
from gateway_security import VerifiedAccess
from sdk_transports import HttpConnector
from universal_router import RouteDenied, RouteBusy


class GuardedFailoverSession:
    """Trusted local SDK facade, not a hostile Python sandbox.

    No raw session delegation, subscription, sampling or notification exposure.
    Each admitted operation and progress event rechecks the selected endpoint,
    verified bearer and local release gate. Never retries or migrates work.
    """
    def __init__(self, session, checkpoint):
        self._session = session
        self._checkpoint = checkpoint
        self._open = True
        self._busy = False
        self._owner = asyncio.current_task()

    def close(self):
        self._open = False
        self._session = None
        self._checkpoint = None

    async def _check(self):
        if not self._open or self._checkpoint is None:
            raise RouteDenied('Guarded session closed')
        await self._checkpoint()
        if not self._open:
            raise RouteDenied('Guarded session closed')

    async def _invoke(self, method, *args, **kwargs):
        if not self._open or asyncio.current_task() is not self._owner:
            raise RouteDenied('Guarded session unavailable outside its owning context')
        if self._busy:
            raise RouteBusy('Guarded session already executing')
        self._busy = True
        active = True
        progress = kwargs.get('progress_callback')
        try:
            if progress is not None:
                if method != 'call_tool' or not callable(progress):
                    raise RouteDenied('Invalid progress handler')
                async def forward(*a, **kw):
                    if not active or not self._busy:
                        raise RouteDenied('Operation no longer active')
                    try:
                        await self._check()
                        if not active or not self._busy:
                            raise RouteDenied('Operation no longer active')
                        await progress(*a, **kw)
                    except BaseException:
                        self.close()
                        raise
                kwargs['progress_callback'] = forward
            await self._check()
            result = await getattr(self._session, method)(*args, **kwargs)
            active = False
            await self._check()
            return result
        except BaseException:
            # A cancelled/failed operation may already have executed remotely.
            # Invalidate this facade; never replay or silently reconnect.
            self.close()
            raise
        finally:
            active = False
            self._busy = False

    async def list_tools(self, **kwargs):
        return await self._invoke('list_tools', **kwargs)

    async def call_tool(self, name, arguments=None, *, progress_callback=None, **kwargs):
        if progress_callback is not None:
            kwargs['progress_callback'] = progress_callback
        return await self._invoke('call_tool', name, arguments, **kwargs)

    async def list_resources(self, **kwargs):
        return await self._invoke('list_resources', **kwargs)

    async def list_resource_templates(self, **kwargs):
        return await self._invoke('list_resource_templates', **kwargs)

    async def read_resource(self, uri):
        return await self._invoke('read_resource', uri)

    async def list_prompts(self, **kwargs):
        return await self._invoke('list_prompts', **kwargs)

    async def get_prompt(self, name, arguments=None):
        return await self._invoke('get_prompt', name, arguments)


class FreshSessionFailover:
    """One local owner, one event loop, one session at a time.
    Login callback must perform fresh audience-specific authorization with the
    reviewed IdP; this class cannot establish interactive login itself.
    Endpoint-specific identities are explicit, not inferred from a shared name.
    A yielded session must not be retained or used outside its context.
    No background health changes while an operation is running.
    """
    def __init__(self, monitor, verifiers, identities, *, confirm):
        if confirm != 'ENABLE REVIEWED LOCAL FAILOVER' or type(monitor) is not ConnectivityMonitor:
            raise ValueError('Explicit local failover review required')
        endpoints={e.url:e for e in monitor.endpoints}
        if set(verifiers)!=set(endpoints) or set(identities)!=set(endpoints):
            raise ValueError('Every endpoint needs separate reviewed authorization')
        if len({id(v) for v in verifiers.values()})!=len(endpoints):
            raise ValueError('Separate verifier required per endpoint')
        for url,e in endpoints.items():
            v=verifiers[url]; i=identities[url]
            if (type(v) not in (JWTAccessVerifier,IntrospectionVerifier) or
                (v.issuer,v.audience)!=(e.issuer,e.audience) or
                type(v.assurance_policy) is not AssurancePolicy or
                (type(v) is JWTAccessVerifier and not callable(v.active_check)) or
                type(i) is not tuple or len(i)!=3 or i[0]!=e.issuer or
                not all(type(s) is str and s and len(s)<=8192 for s in i)):
                raise ValueError('Exact reviewed verifier, assurance and identity required')
        self.monitor=monitor; self.endpoints=MappingProxyType(endpoints)
        self.verifiers=MappingProxyType(dict(verifiers));self.identities=MappingProxyType(dict(identities))
        self.assurances=MappingProxyType({k:v.assurance_policy for k,v in verifiers.items()})
        self._busy=False; self._used=set(); self._checkpoint_lock=asyncio.Lock()

    async def _poll(self):
        # Serialize through _busy; network health checks are blocking I/O.
        # Shield + join on cancellation so another caller never races the monitor.
        task=asyncio.create_task(asyncio.to_thread(self.monitor.poll))
        try: return await asyncio.shield(task)
        except asyncio.CancelledError:
            await task
            raise

    async def _verified(self,url,token):
        v=self.verifiers[url];e=self.endpoints[url]
        if (v.assurance_policy is not self.assurances[url] or
            (v.issuer,v.audience)!=(e.issuer,e.audience) or
            (type(v) is JWTAccessVerifier and not callable(v.active_check))):
            raise RouteDenied('Endpoint verifier review changed')
        try: result=await v.verify(token)
        except Exception: raise RouteDenied('Fresh endpoint authentication failed') from None
        if (type(result) is not VerifiedAccess or result.identity!=self.identities[url] or
            result.audiences!=frozenset({e.audience}) or result.expires_at<=time.time() or
            v.assurance_policy is not self.assurances[url]):
            raise RouteDenied('Fresh endpoint authentication failed')
        return result

    @asynccontextmanager
    async def new_session(self, login, *, guarded=False, enrollment=None):
        """Select a healthy route and initialize *one* fresh MCP session.
        login(endpoint) is trusted local async code, not a remote MCP tool.
        It must obtain a new bearer; never pass the old one to another route.
        Errors after initialization propagate; no retry, even on disconnect.
        Use guarded=True for per-operation authorization and progress checks.
        Legacy raw mode is retained only for existing trusted local callers.
        """
        if type(guarded) is not bool or self._busy or not callable(login): raise RouteDenied('Local session unavailable')
        if enrollment is not None and (not guarded or not callable(enrollment)):
            raise RouteDenied("Guarded enrollment required")
        async def checked(url, token):
            result=await self._verified(url,token)
            if enrollment is not None and enrollment(url,result) is not True:
                raise RouteDenied("Local enrollment changed")
            return result
        self._busy=True
        try:
            choice=await self._poll();url=choice.get('recommended_endpoint')
            if url not in self.endpoints: raise RouteDenied('No reviewed healthy endpoint')
            if len(self._used)>=4096: raise RouteDenied('Local credential history full; review required')
            e=self.endpoints[url]
            try:
                async with asyncio.timeout(300): token=await login(e)
            except Exception: raise RouteDenied('Fresh endpoint login failed') from None
            if (type(token) is not str or not 0<len(token)<=32768 or not token.isascii()
                or any(not 32<ord(c)<127 for c in token)):
                raise RouteDenied('Fresh endpoint login failed')
            access=await checked(url,token)
            if access.credential_id in self._used: raise RouteDenied('Credential reuse denied')
            # Gate and recommendation recheck after login and before transmitting bearer.
            if (await self._poll()).get('recommended_endpoint')!=url:
                raise RouteDenied('Endpoint changed during login; start a fresh session')
            again=await checked(url,token)
            if (again.identity,again.credential_id,again.scopes)!=(access.identity,access.credential_id,access.scopes):
                raise RouteDenied('Endpoint authorization changed')
            # Recheck trusted gates after any awaits. No automatic alternate login/retry.
            try: allowed=all(self.monitor.gate(x) is True for x in self.endpoints.values())
            except Exception: allowed=False
            if not allowed: raise RouteDenied('Endpoint review changed')
            self._used.add(access.credential_id)
            connector=HttpConnector(url,headers=(('Authorization','Bearer '+token),))
            async with connector() as session:
                # Remote initialization is not proof of continued authorization.
                current=await checked(url,token)
                if (current.identity,current.credential_id,current.scopes)!=(access.identity,access.credential_id,access.scopes):
                    raise RouteDenied('Endpoint authorization changed')
                try: allowed=all(self.monitor.gate(x) is True for x in self.endpoints.values())
                except Exception: allowed=False
                if not allowed: raise RouteDenied('Endpoint review changed')
                if not guarded:
                    yield session
                else:
                    async def checkpoint():
                        # SDK progress callbacks may run in another task. Serialize
                        # monitor/verifier checks, including concurrent final checks.
                        async with self._checkpoint_lock:
                            if (await self._poll()).get('recommended_endpoint') != url:
                                raise RouteDenied('Endpoint unavailable or review changed; fresh session required')
                            latest = await checked(url, token)
                            if (latest.identity, latest.credential_id, latest.scopes) != (access.identity, access.credential_id, access.scopes):
                                raise RouteDenied('Endpoint authorization changed')
                            try:
                                allowed = all(self.monitor.gate(x) is True for x in self.endpoints.values())
                            except Exception:
                                allowed = False
                            if not allowed or self.monitor.report().get('recommended_endpoint') != url:
                                raise RouteDenied('Endpoint review changed')
                    facade = GuardedFailoverSession(session, checkpoint)
                    try:
                        yield facade
                    finally:
                        facade.close()
        finally:
            self._busy=False
