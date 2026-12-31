"""Explicitly opt-in upstream MCP SDK 2.x candidate. No upgrades to V1 runtime.
Uses Client auto negotiation. Preserves standard typed results and _meta; the
SDK itself drops unknown non-standard fields. Actual SDK integration not yet run.
"""
from contextlib import asynccontextmanager
from importlib.metadata import version
import re
from sdk_transports import HttpConnector, StdioConnector, origin

def check_version():
    v=version('mcp')
    if not re.fullmatch(r'2\.\d+\.\d+',v):raise RuntimeError('Use a separately reviewed stable MCP SDK 2.x environment')
    return v

def hooks(url):
    allowed=origin(url)
    async def request(req):
        if origin(str(req.url))!=allowed:raise RuntimeError('Cross-origin request blocked')
    async def response(resp):
        if 300<=resp.status_code<400:raise RuntimeError('Configure the canonical reviewed URL')
    return {'request':[request],'response':[response]}

class V2Session:
    def __init__(self,client):self.client=client
    def __getattr__(self,name):return getattr(self.client,name)
    # Never let SDK response caching serve stale discovery/resource data.
    async def list_tools(self,cursor=None):return await self.client.list_tools(cursor=cursor,cache_mode='bypass')
    async def list_resources(self,cursor=None):return await self.client.list_resources(cursor=cursor,cache_mode='bypass')
    async def list_resource_templates(self,cursor=None):return await self.client.list_resource_templates(cursor=cursor,cache_mode='bypass')
    async def list_prompts(self,cursor=None):return await self.client.list_prompts(cursor=cursor,cache_mode='bypass')
    async def read_resource(self,uri):return await self.client.read_resource(uri,cache_mode='bypass')

@asynccontextmanager
async def v2_connection(connector,*,max_sse_event_size=64*1024*1024):
    check_version()
    from mcp import Client, StdioServerParameters
    if type(max_sse_event_size) is not int or not 1024<=max_sse_event_size<=512*1024*1024:raise ValueError('Invalid event budget')
    if type(connector) is StdioConnector:
        p=StdioServerParameters(command=connector.executable(),args=list(connector.args),cwd=connector.cwd,env=dict(connector.env))
        async with Client(p,mode='auto') as c:yield V2Session(c)
    elif type(connector) is HttpConnector and connector.transport=='streamable-http':
        import httpx2
        from mcp.client.streamable_http import streamable_http_client
        async with httpx2.AsyncClient(headers=dict(connector.headers),timeout=httpx2.Timeout(30,read=300),follow_redirects=False,trust_env=False,verify=True,event_hooks=hooks(connector.url)) as http:
            transport=streamable_http_client(connector.url,http_client=http,max_sse_event_size=max_sse_event_size)
            async with Client(transport,mode='auto') as c:yield V2Session(c)
    else:raise ValueError('Use reviewed v1 legacy SSE connector; no automatic downgrade')

def create_v2_gateway(security,config,state,*,only,explicit_sdk2=False,env=None):
    """Separate SDK 2 candidate entry. Do not run in the original V1 environment.
    Select one approved route; leave legacy SSE and existing host on their SDK.
    """
    from pathlib import Path
    from dataclasses import replace
    from functools import partial
    from mcp_manager import build_routes, read_json
    from integrated_gateway import IntegratedGateway
    from universal_router import RouteDenied
    if explicit_sdk2 is not True:raise RouteDenied('Explicit SDK 2 testing opt-in required')
    check_version()
    config,receipt=Path(config),Path(state)/'approved.json'
    def digests():return tuple(read_json(p)[1] for p in (config,receipt))
    initial=digests();routes,caps,_=build_routes(config,state,only=only,env=env)
    if len(routes)!=1 or digests()!=initial:raise RouteDenied('Review changed')
    r=routes[0]
    if isinstance(r.connect,HttpConnector) and r.connect.transport=='sse':raise RouteDenied('Legacy SSE remains on reviewed v1')
    invalid=False
    def guard():
        nonlocal invalid
        try:invalid=invalid or digests()!=initial
        except Exception:invalid=True
        return not invalid
    return IntegratedGateway(security,[replace(r,connect=partial(v2_connection,r.connect,max_sse_event_size=max(1024,r.max_result_bytes)))],caps,{},review_guard=guard)
