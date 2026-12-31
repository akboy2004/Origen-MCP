"""Check the real FastMCP handler and owner subprocess with a local test identity."""
import asyncio
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

core = Path(__file__).resolve().parents[1] / 'Origen_V64' / 'Core'
node = Path(shutil.which('node')).resolve()


async def check(home):
    from fastmcp import FastMCP, Client
    sys.path.insert(0, str(core))
    from chat_https64 import register_chat
    mcp = FastMCP('Origen local integration test')
    expiry = int(time.time()) + 600
    register_chat(mcp, lambda: (('local', 'fixture', 'chat'), expiry))
    async with Client(mcp) as client:
        tools = {t.name:t for t in await client.list_tools()}
        hints = tools['origen_github_connect'].annotations
        flags = hints.model_dump(by_alias=True)
        assert flags["destructiveHint"] and flags["openWorldHint"]
        assert not any('approve' in key or 'install' in key for key in tools)
        proposal = await client.call_tool('origen_github_connect', {
            'repository':'https://github.com/example/length-mcp'})
        job = proposal.structured_content
        assert job['state'] == 'pending'
        args = {'ticket':job['ticket']}
        result = await client.call_tool('origen_studio_status', args)
        assert result.structured_content['state'] == 'pending'
        await client.call_tool('origen_studio_cancel', args)
        result = await client.call_tool('origen_studio_status', args)
        assert result.structured_content['state'] == 'cancelled'
        assert not (home / 'OrigenMCP-V64' / 'GitHubServers').exists()
        print('PASS FastMCP request, owner IPC, pending, status and cancel. No package install.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(HOME=tmp, USERPROFILE=tmp, LOCALAPPDATA=tmp, FASTMCP_HOME=tmp,
                          ORIGEN_NODE_PATH=str(node), ORIGEN_NODE_SHA256=hashlib.sha256(node.read_bytes()).hexdigest())
        subprocess.run([str(node),'--input-type=module','-e',"""
            import {locations,stageInstall} from './install61.mjs';
            import {Studio} from './studio61.mjs';
            import {ChatAccess} from './chat64.mjs';
            const site=locations();await stageInstall(site);
            const queue=new Studio(site.queue);
            new ChatAccess(queue).change({mode:'https'});
            queue.close();
        """], cwd=core, check=True)
        asyncio.run(check(Path(tmp)))
