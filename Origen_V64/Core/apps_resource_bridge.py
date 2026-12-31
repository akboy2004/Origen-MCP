"""Host-side MCP Apps resource retrieval, not a browser/iframe renderer.
The trusted host supplies negotiated capability and must sandbox/review UI code.
No URLs fetched by the gateway; all reads go through ordinary MCP permissions.
"""
from universal_router import _field, RouteDenied, RouteFailure
MIME='text/html;profile=mcp-app'
EXT='io.modelcontextprotocol/ui'

def app_uri(tool):
    meta=_field(tool,'_meta','meta',default={}) or {}
    if not isinstance(meta,dict):raise RouteFailure('Invalid UI metadata')
    ui=meta.get('ui',{}) or {}
    if not isinstance(ui,dict):raise RouteFailure('Invalid UI metadata')
    uri=ui.get('resourceUri');legacy=meta.get('ui/resourceUri')
    if uri is not None and legacy is not None and uri!=legacy:raise RouteFailure('Conflicting UI resource references')
    uri=uri if uri is not None else legacy
    if uri is None:return None
    if not isinstance(uri,str) or not uri.startswith('ui://') or len(uri)>8192 or any(ord(c)<33 or ord(c)==127 for c in uri):raise RouteFailure('Invalid UI resource identifier')
    return uri

async def read_app(runtime,verify,sid,tool_name,*,negotiated_mime_types):
    if MIME not in negotiated_mime_types:raise RouteDenied('Client did not negotiate MCP Apps')
    tools=await runtime.dispatch(verify,'tools/list',{'server_id':sid})
    selected=[t for t in tools if _field(t,'name')==tool_name]
    if len(selected)!=1:raise RouteDenied('Tool unavailable')
    uri=app_uri(selected[0])
    if uri is None:raise RouteFailure('Tool has no MCP App')
    result=await runtime.dispatch(verify,'resources/read',{'server_id':sid,'uri':uri})
    contents=_field(result,'contents',default=[])
    if not any(str(_field(c,'uri'))==uri and _field(c,'mimeType','mime_type')==MIME for c in contents):raise RouteFailure('Expected app HTML resource missing')
    return result # native HTML, metadata and CSP preserved; never executed here
