"""Local process-only MCP SDK v1 tools bridge; no TCP or HTTP server.
The OS user and launching client are trusted. Do not expose this process via an
unauthenticated network bridge. Remote OAuth must use IntegratedGateway instead.
"""
from __future__ import annotations
import argparse
import asyncio
import secrets
import time
from gateway_security import GatewaySecurity, Grant, VerifiedAccess
from integrated_gateway import IntegratedGateway
from sdk_transports import _sdk_version
from universal_router import RouteDenied, RouteFailure, RouteBusy

ISSUER='urn:origen:local-process'
AUDIENCE='urn:origen:local-stdio'
IDENTITY=(ISSUER,'local-owner','local-stdio-client')

def local_security(sid):
    # This is an OS-local trust boundary, explicitly selected by local operator.
    # It is NOT an OAuth verifier and cannot authorize a public endpoint.
    credential=secrets.token_hex(32)
    grants=(Grant(sid,'discover'),Grant(sid,'call',all_keys=True))
    security=GatewaySecurity(ISSUER,AUDIENCE,{IDENTITY:grants})
    async def verify():
        return VerifiedAccess(*IDENTITY,frozenset({AUDIENCE}),frozenset(),time.time()+3600,credential)
    return security,verify

def create_server(runtime,verify,sid):
    """Use v1 direct typed result return, not a generic JSON-as-text wrapper.
    Single selected upstream keeps tool names/schema unchanged; configure a
    separate local STDIO client entry per server. Does not advertise unsupported
    resources/prompts/sampling capabilities on the SDK-facing local bridge yet.
    """
    from mcp.server.lowlevel import Server
    from mcp.types import CallToolResult, Tool
    server=Server('Origen-'+sid)
    @server.list_tools()
    async def list_tools():
        result=await runtime.dispatch(verify,'tools/list',{'server_id':sid})
        return [item if isinstance(item,Tool) else Tool.model_validate(item) for item in result]
    @server.call_tool()
    async def call_tool(name,arguments):
        try:
            ctx=server.request_context
            token=getattr(getattr(ctx,'meta',None),'progressToken',None)
            async def relay(progress,total=None,message=None):
                await ctx.session.send_progress_notification(token,progress,total,message)
            result=await runtime.dispatch(verify,'tools/call',{'server_id':sid,'name':name,'arguments':arguments},progress_callback=relay if token is not None else None)
            return result if isinstance(result,CallToolResult) else CallToolResult.model_validate(result)
        except (RouteDenied,RouteFailure,RouteBusy):
            raise RuntimeError('Origen operation unavailable; inspect local configuration and upstream state before retrying') from None
        except Exception:
            raise RuntimeError('Origen operation failed; inspect local upstream state before retrying') from None
    return server

async def run(args):
    _sdk_version()
    from mcp.server.stdio import stdio_server
    security,verify=local_security(args.server)
    runtime=IntegratedGateway.from_reviewed_config(security,args.config,args.state,only=args.server)
    try:
        # Check local approval without starting an upstream process.
        if args.server not in await runtime.dispatch(verify,'servers/list'):
            raise RouteDenied('Selected server not locally approved')
        server=create_server(runtime,verify,args.server)
        async with stdio_server() as (read,write):
            await server.run(read,write,server.create_initialization_options())
    finally:
        await runtime.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',required=True); p.add_argument('--state',required=True); p.add_argument('--server',required=True)
    p.add_argument('--trust-local-client',action='store_true',required=True,help='Explicitly trust the local launching process only')
    args=p.parse_args(); asyncio.run(run(args))

if __name__=='__main__': main()
