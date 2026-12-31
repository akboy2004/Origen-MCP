"""Optional local acceptance on Codex app-server. No model prompt, sign-in or live config edits."""
import asyncio, base64, hashlib, json, os, shutil, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
NAME='origen-v64'
async def request(proc,seq,method,**params):
    proc.stdin.write((json.dumps(dict(id=seq,method=method,params=params))+'\n').encode())
    await proc.stdin.drain()
    while True:
        line=await asyncio.wait_for(proc.stdout.readline(),25)
        if not line:raise RuntimeError('Transport stopped: '+method)
        msg=json.loads(line)
        if msg.get('id')!=seq:continue
        if 'error' in msg:raise RuntimeError(method+' failed: '+str(msg['error'].get('message',''))[:200])
        return msg['result']
async def run(home):
    codex=shutil.which('codex')
    node=shutil.which('node')
    assert codex and node
    env={k:v for k,v in os.environ.items() if k in ['PATH','SystemRoot','WINDIR','TEMP','TMP','LANG']}
    env.update(CODEX_HOME=home,HOME=home,USERPROFILE=home,LOCALAPPDATA=home)
    async def execute(*cmd):
        p=await asyncio.create_subprocess_exec(*cmd,cwd=home,env=env,stdout=-1,stderr=-1)
        out,err=await asyncio.wait_for(p.communicate(),240)
        if p.returncode:raise RuntimeError('Local CLI failed: '+str(cmd[-1])+' '+err.decode(errors='replace')[:300])
        return out.decode()
    setup=(node,str(ROOT/'launch61.mjs'))
    file=Path(home)/'config.toml'
    old=b'# isolated private test\ncheck_for_update_on_startup = false\n[analytics]\nenabled = false\n'
    file.write_bytes(old)
    assert 'registered' in await execute(*setup,'install')
    conf=json.loads(await execute(codex,'mcp','get',NAME,'--json'))
    assert conf['transport']['args']==[str(Path(home)/'OrigenMCP-V64'/'Core'/'desktop64.mjs')] and conf['enabled']
    proc=await asyncio.create_subprocess_exec(codex,'app-server',cwd=home,env=env,stdin=-1,stdout=-1,stderr=-3,limit=4*1024*1024)
    try:
        await request(proc,1,'initialize',clientInfo=dict(name='origen_local_test',version='64'),capabilities=dict(experimentalApi=True))
        proc.stdin.write(b'{"method":"initialized","params":{}}\n')
        listing=await request(proc,2,'mcpServerStatus/list',serverName=NAME)
        entry=next(t for t in listing['data'] if t['name']==NAME)
        assert set(entry['tools'])=={'origen_ping','origen_status','origen_version','origen_preview_sample','origen_preview_request','origen_preview_status','origen_preview_collect','origen_preview_cancel','origen_image_request','origen_connection_health','origen_studio_capabilities','origen_scene_request','origen_metahuman_request','origen_studio_status','origen_studio_cancel','origen_studio_collect','origen_editor_request','origen_editor_catalog','origen_project_open','origen_project_read','origen_project_save','origen_project_history','origen_project_close','origen_find_tools','origen_request_tool','origen_github_connect'},list(entry['tools'])
    finally:
        proc.stdin.close()
        try:await asyncio.wait_for(proc.wait(),4)
        except asyncio.TimeoutError:
            proc.terminate()
            await proc.wait()
    # Independently call the exact registered command over an isolated stdio client, no Codex turn.
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    transport=conf['transport']
    server=StdioServerParameters(command=transport['command'],args=transport['args'],env=env,cwd=home)
    async with stdio_client(server) as streams,ClientSession(*streams) as session:
        await session.initialize()
        assert len((await session.list_tools()).tools)==26
        health=await session.call_tool('origen_connection_health',{})
        assert health.structuredContent['desktop']==64 and health.structuredContent['previewsPaused'] is False
        result=await session.call_tool('origen_ping',{})
        assert json.loads(result.content[0].text)['status']=='connected'
        block=(await session.call_tool('origen_preview_sample',{})).content[0]
        assert block.type=='image' and block.mimeType=='image/png'
        png=base64.b64decode(block.data,validate=True)
        assert png==(ROOT/'evidence/V55_Blender.png').read_bytes()
        init=await session.call_tool('origen_preview_request',dict(engine='unity',shape='cube',color='b2a067',size_mm=250))
        assert not init.isError and init.structuredContent['state']=='pending'
        auth=dict(ticket=init.structuredContent['ticket'])
        assert (await session.call_tool('origen_preview_collect',auth)).isError
        assert (await session.call_tool('origen_preview_cancel',auth)).structuredContent['state']=='cancelled'
        assert (await session.call_tool('origen_preview_status',auth)).structuredContent['state']=='cancelled'
    assert 'removed' in await execute(*setup,'remove')
    assert file.read_bytes()==old
    assert json.loads(await execute(codex,'mcp','list','--json'))==[]
    print(json.dumps(dict(client=(await execute(codex,'--version')).strip(),codex_app_server_tools=26,call_client="MCP Python SDK",local_ping=True,queue_request_and_cancel=True,png_bytes=len(png),
        png_sha256=hashlib.sha256(png).hexdigest(),original_config_restored=True,temporary_home=True,model_turns=0)))
if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='origen-acceptance-') as d:asyncio.run(run(str(Path(d).resolve())))
