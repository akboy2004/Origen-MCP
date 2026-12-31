"""V13 composition root for trusted host code. No HTTP listener or OAuth issuer.
A real remote host MUST supply a verified async access-token callback per request.
"""
from __future__ import annotations
import asyncio
import hashlib
import json
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from gateway_security import GatewaySecurity
from mcp_manager import build_routes, read_json, LIMIT
from capability_sdk import v1_capability_connector
from persistent_router import PersistentRouter, gateway_partition
from universal_router import RouteDenied, RouteFailure, _field, _json_bytes

class IntegratedGateway:
    def __init__(self, security, routes, caps, pools, *, review_guard=None):
        if not isinstance(security, GatewaySecurity):
            raise ValueError('Verified identity policy required')
        self._security = security
        self._review_guard = review_guard
        self._closed = False
        self._router = PersistentRouter(routes, self._authorize, grants=caps,
                                        pool_policies=pools, partition=gateway_partition(security))

    @classmethod
    def from_reviewed_config(cls, security, config, state, *, env=None, only=None):
        # Use the SDK resource URI adapter, not a different runtime or SDK downgrade.
        config, approved = Path(config), Path(state)/'approved.json'
        def digest():
            return tuple(read_json(p)[1] for p in (config, approved))
        initial = digest()
        routes, caps, pools = build_routes(config,state,env=env,only=only)
        if digest() != initial:
            raise RouteDenied('Local configuration changed; review and reopen')
        routes = [replace(r,connect=v1_capability_connector(r.connect)) for r in routes]
        invalidated = False
        def unchanged():
            nonlocal invalidated
            if invalidated: return False
            try:
                current = []
                for path in (config, approved):
                    with path.open('rb') as f: raw = f.read(LIMIT+1)
                    if len(raw) > LIMIT: raise ValueError('Oversize config')
                    current.append(hashlib.sha256(raw).hexdigest())
                invalidated = tuple(current) != initial
            except Exception: invalidated = True
            return not invalidated
        return cls(security,routes,caps,pools,review_guard=unchanged)

    def _check_review(self):
        if self._closed or (self._review_guard is not None and self._review_guard() is not True):
            raise RouteDenied('Gateway unavailable; review local configuration and reopen')

    async def _authorize(self, handle, server, action, key=None):
        self._check_review()
        allowed = await self._security.authorize(handle, server, action, key)
        self._check_review()
        return allowed

    async def dispatch(self, verify, method, params=None, *, progress_callback=None):
        """Trusted host API: verify is a trusted closure, NEVER client-supplied data.
        Params contain only routing and normal MCP arguments. Native typed results
        are returned as-is, not converted into strings or summary objects.
        """
        self._check_review()
        if not isinstance(method,str): raise RouteFailure('Unknown operation')
        p = {} if params is None else params
        if not isinstance(p,dict): raise RouteFailure('Invalid operation parameters')
        _json_bytes(p, 65*1024*1024)
        p = json.loads(json.dumps(p,ensure_ascii=False,allow_nan=False))
        fields = {
            'servers/list': (set(),set()),
            'tools/list': ({'server_id'},{'server_id'}),
            'tools/call': ({'server_id','name','arguments'},{'server_id','name'}),
            'resources/list': ({'server_id'},{'server_id'}),
            'resources/templates/list': ({'server_id'},{'server_id'}),
            'resources/read': ({'server_id','uri'},{'server_id','uri'}),
            'prompts/list': ({'server_id'},{'server_id'}),
            'prompts/get': ({'server_id','name','arguments'},{'server_id','name'}),
            'capabilities/get': ({'server_id'},{'server_id'}),
        }
        if method not in fields: raise RouteFailure('Unsupported operation; no capability advertised')
        allowed, required = fields[method]
        if set(p)-allowed or not required<=set(p): raise RouteFailure('Invalid operation parameters')
        running = True
        async def progress(*a, **kw):
            if not running: return
            await progress_callback(*a, **kw)
        try:
            async with self._security.request(verify) as h:
                r = self._router
                sid = p.get('server_id')
                if method == 'servers/list': out = await r.list_servers(h)
                elif method == 'tools/list':
                    # Recheck item grants after the full discovery finishes.
                    out = await r.list_tools(h,sid)
                    out = [t for t in out if await self._authorize(h,sid,'call',_field(t,'name'))]
                    await r._check(h,sid,'discover')
                elif method == 'tools/call': out = await r.call_tool(h,sid,p['name'],p.get('arguments'),progress_callback=progress if progress_callback else None)
                elif method == 'resources/list': out = await r.list_resources(h,sid)
                elif method == 'resources/templates/list': out = await r.list_resource_templates(h,sid)
                elif method == 'resources/read': out = await r.read_resource(h,sid,p['uri'])
                elif method == 'prompts/list': out = await r.list_prompts(h,sid)
                elif method == 'prompts/get': out = await r.get_prompt(h,sid,p['name'],p.get('arguments'))
                else:
                    async with r.workflow(h,sid) as w: out = await w.capabilities()
                self._check_review()
                return out
        finally: running = False

    async def close(self):
        self._closed=True
        return await self._router.aclose()

    def health(self):
        """Local trusted operator only."""
        return self._router.health()
