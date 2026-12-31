from security_core import sdk_field
import asyncio
import http.client
import json
import re
from professional_server import mcp, require_owner
from result_fidelity import unique_object
from mcp.types import ToolAnnotations

READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
LOCK = asyncio.Lock()
LIMIT = 2 * 1024 * 1024
PROTOCOL = '2025-11-25'


def _request(method, payload, headers):
    conn = http.client.HTTPConnection('127.0.0.1', 8000, timeout=15)
    try:
        conn.request(method, '/mcp', body=json.dumps(payload).encode('utf-8') if payload is not None else None, headers=headers)
        response = conn.getresponse()
        session = response.getheader('Mcp-Session-Id')
        content_type = response.getheader('Content-Type', '')
        raw = response.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise RuntimeError('Unreal response exceeds size limit')
        if response.status >= 400:
            raise RuntimeError(f'Unreal MCP HTTP {response.status}')
        if not raw.strip():
            return None, session
        if 'application/json' not in content_type.lower():
            raise RuntimeError('Expected JSON response from local Unreal MCP')
        data = json.loads(raw, object_pairs_hook=unique_object)
        if not isinstance(data, dict) or 'error' in data:
            raise RuntimeError('Unreal returned a JSON-RPC error')
        if payload is not None and 'id' in payload and data.get('id') != payload['id']:
            raise RuntimeError('Unreal response ID mismatch')
        return data, session
    finally:
        conn.close()


def _discover(tool, args):
    if tool not in ('list_toolsets', 'describe_toolset'):
        raise PermissionError('Discovery tools only')
    headers = {'Accept': 'application/json, text/event-stream', 'Content-Type': 'application/json'}
    init, session = _request('POST', {'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':PROTOCOL,'capabilities':{},'clientInfo':{'name':'OrigenUnrealDiscovery','version':'1.0.0'}}}, headers)
    if not session or not re.fullmatch(r'[!-~]{1,256}',session) or not init or init.get('result', {}).get('protocolVersion') != PROTOCOL:
        raise RuntimeError('Unreal session or protocol negotiation failed')
    headers['Mcp-Session-Id'] = session
    headers['MCP-Protocol-Version'] = PROTOCOL
    try:
        _request('POST', {'jsonrpc':'2.0','method':'notifications/initialized'}, headers)
        data, _ = _request('POST', {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':tool,'arguments':args}}, headers)
        result = data.get('result') if data else None
        if not isinstance(result, dict) or result.get('isError'):
            raise RuntimeError('Unreal discovery tool failed')
        return result
    finally:
        try:
            _request('DELETE', None, headers)
        except Exception:
            pass  # Some MCP servers do not support client-initiated session termination.


async def _authorized_discover(tool, args):
    require_owner()
    async with LOCK:
        require_owner()
        result = await asyncio.to_thread(_discover, tool, args)
        require_owner()
        return result


@mcp.tool(annotations=READ)
async def origen_unreal_list_toolsets() -> dict:
    """Read available Unreal Editor toolsets through the local MCP server. No edits."""
    return await _authorized_discover('list_toolsets', {})


@mcp.tool(annotations=READ)
async def origen_unreal_describe_toolset(toolset_name: str) -> dict:
    """Read the installed schema of a named Unreal toolset. No edits."""
    if not re.fullmatch(r'[A-Za-z0-9_.]{1,200}', toolset_name):
        raise ValueError('Supply an exact toolset name returned by discovery')
    return await _authorized_discover('describe_toolset', {'toolset_name':toolset_name})


from model_server import app, url
from bridge_access import OriginGuard
from node_bridge import node_call, UNITY
from professional_server import upstream
from result_fidelity import native_result
from fastmcp.tools import ToolResult
from mcp.types import TextContent
from asset_tools import register

register(mcp,require_owner)

@mcp.tool(annotations=READ)
async def origen_auth_check() -> dict:
    """Check owner enrollment without returning identity or token details."""
    return {'gateway':'Origen MCP','authenticated':True,'authorized':True,'profile':'V64','mfa_verified':None}

@mcp.tool(annotations=READ)
async def origen_ping() -> dict:
    """Check that the pinned local Node gateway can answer."""
    result=await node_call('origen_ping',require_owner)
    if sdk_field(result, "is_error", "isError"):raise ValueError('Gateway unavailable')
    return json.loads(result.content[0].text)

@mcp.tool(annotations=READ)
async def origen_status() -> dict:
    """List current connection states without forwarding configuration."""
    result=await node_call('origen_status',require_owner)
    if sdk_field(result, "is_error", "isError"):raise ValueError('Status unavailable')
    return {'servers':json.loads(result.content[0].text)}

@mcp.tool(annotations=READ)
async def origen_version() -> dict:
    """Get the live bundled gateway version and bridge revision."""
    result=await node_call('origen_version',require_owner)
    if sdk_field(result, "is_error", "isError"):raise ValueError("Version unavailable")
    return {'security_build':'V64','gateway':json.loads(result.content[0].text)}

@mcp.tool(annotations=READ)
async def origen_unity_live_check() -> ToolResult:
    """Inspect Unity Vector3 via the reviewed reflection route."""
    return native_result(await node_call(UNITY,require_owner),tool_result=ToolResult,text_content=TextContent)

@mcp.tool(annotations=READ)
async def origen_blender_status() -> ToolResult:
    """Inspect the configured local Blender addon."""
    return await upstream("get_addon_status",{})

@mcp.tool(annotations=READ)
async def origen_blender_scene() -> ToolResult:
    """Read the active Blender scene through the inspection policy."""
    return await upstream("get_scene_info",{})

@mcp.tool(annotations=READ)
async def origen_blender_look(mode:str="viewport",shading:str="solid",target:str="",max_size:int=1280) -> ToolResult:
    """View the active scene within the inspection budget."""
    args=dict(mode=mode,shading=shading,max_size=max_size)
    if target:args['target']=[target]
    if mode=='angles':args['views']=['front','back','left','right','top','three_quarter']
    return await upstream('look',args)

if __name__=="__main__":
    raise SystemExit("Use gateway_v52.py for this build.")

def serve():
    import uvicorn
    uvicorn.run(OriginGuard(app.http_app(path="/mcp"),url),host='127.0.0.1',port=8767,
                proxy_headers=False,access_log=False,log_level='warning')
