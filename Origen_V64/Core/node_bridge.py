"""Local SDK bridge to the bundled Node gateway. Only diagnostics and fixed Unity probe."""
from pathlib import Path
import os
import hashlib
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from security_core import sdk_field, discover_tools, validate_isolated, bound_result

ROOT=Path(__file__).resolve().parent/'origen-mcp'
UNITY='unityMCP__unity_reflect_c838d6d062ca9fd7'
TOOLS={'origen_version':{},'origen_status':{},'origen_ping':{},
       UNITY:{'action':'get_type','class_name':'UnityEngine.Vector3'}}


def pinned(path,digest):
    path=Path(path)
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ValueError("Reviewed local file required")
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
            raise PermissionError("Local artifact changed")
    return str(path)


async def node_call(name,check):
    if name not in TOOLS: raise PermissionError("Unreviewed operation")
    check()
    node=pinned(os.environ['ORIGEN_NODE_PATH'],os.environ['ORIGEN_NODE_SHA256'])
    cfg=pinned(os.environ['ORIGEN_NODE_CONFIG'],os.environ['ORIGEN_NODE_CONFIG_SHA256'])
    launch=StdioServerParameters(command=node,cwd=ROOT,
        args=[str(ROOT/'src'/'cli.mjs'),'serve','--no-dashboard','--config',cfg])
    async with asyncio.timeout(45):
        with open(os.devnull,'w') as err:
            async with stdio_client(launch,errlog=err) as streams:
                async with ClientSession(*streams) as session:
                    await session.initialize()
                    listing=await discover_tools(session)
                    if name not in listing:raise PermissionError("Tool not approved")
                    await validate_isolated(sdk_field(listing[name], "input_schema", "inputSchema"),TOOLS[name])
                    check()
                    pinned(cfg,os.environ["ORIGEN_NODE_CONFIG_SHA256"])
                    result=await session.call_tool(name,arguments=TOOLS[name])
                    check()
                    pinned(cfg,os.environ["ORIGEN_NODE_CONFIG_SHA256"])
                    bound_result(result)
                    return result
