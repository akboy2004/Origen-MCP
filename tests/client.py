"""Check real V64 discovery from Python SDK 1.x against a fresh local staging folder."""
import asyncio, json, os, shutil, subprocess, tempfile
from importlib.metadata import version
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[1]
async def check(home):
    node=shutil.which('node')
    env={'HOME':home, 'USERPROFILE':home, 'LOCALAPPDATA':home}
    subprocess.run([node,'--input-type=module','-e',
        "import {stageInstall,locations} from './Origen_V64/Core/install61.mjs'; await stageInstall(locations());"],
        check=True,cwd=ROOT,env=dict(os.environ,**env))
    target=Path(home)/'OrigenMCP-V64'/'Core'/'desktop64.mjs'
    cfg=StdioServerParameters(command=node,args=[str(target)],cwd=home,env=env)
    async with stdio_client(cfg) as (reader,writer), ClientSession(reader,writer) as client:
        hello=await client.initialize()
        tools=[t.name for t in (await client.list_tools()).tools]
        assert len(tools)==len(set(tools))==26
        print('Python MCP',version('mcp'),'negotiated',hello.protocolVersion,'and listed',len(tools),'tools.')
        assert json.loads((await client.call_tool('origen_ping',{})).content[0].text)['status']=='connected'
        assert (await client.call_tool('origen_connection_health',{})).structuredContent['desktop']==64
        plan=json.loads((ROOT/'Origen_V64'/'Transit-Plan.json').read_bytes())
        proposal=await client.call_tool('origen_scene_request',plan)
        ticket={'ticket':proposal.structuredContent['ticket']}
        for name,expected in [('status','pending'),('cancel','cancelled')]:
            result=await client.call_tool('origen_studio_'+name,ticket)
            assert result.structuredContent['state']==expected
        print('Ping, desktop revision 64, transit plan, pending status and cancellation passed. No model call.')
with tempfile.TemporaryDirectory() as home:
    asyncio.run(asyncio.wait_for(check(home),timeout=25))
