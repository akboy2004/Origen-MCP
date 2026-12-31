"""Codex-free private transport test. The MCP SDK substitutes for the remote ChatGPT client."""
import os,sys,json,asyncio,tempfile,subprocess,shutil
from pathlib import Path
from contextlib import AsyncExitStack
import pexpect
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from playwright.async_api import async_playwright

root=Path(__file__).resolve().parents[1]
app=root/'Origen_V64'
async def run(home):
    Path(home,'origen-test-only').touch()
    env=dict(PATH=os.environ['PATH'],HOME=home,LANG='C.UTF-8')
    def start():
        s=pexpect.spawn(shutil.which('node'),['Core/launch61.mjs','chatgpt'],cwd=str(app),env=env,encoding='utf-8',timeout=25)
        s.expect(r'http://127\.0\.0\.1:\d+/\?chat#[a-f0-9]{64}')
        url=s.match.group()
        s.expect('Press Enter')
        return s,url
    def stop(s):
        s.sendline('');s.expect(pexpect.EOF);s.close()
    registration=pexpect.spawn(shutil.which('node'),['Core/launch61.mjs','hub'],cwd=str(app),env=env,encoding='utf-8',timeout=30)
    for prompt,answer in [('A add','A'),('Short unique','units'),('MCP URL',shutil.which('node')),('Arguments as',json.dumps([str(root/'tests/hub-server.mjs')])),('Type CONNECT','CONNECT')]:
        registration.expect_exact(prompt);registration.sendline(answer)
    registration.expect_exact('Saved.');registration.expect(pexpect.EOF);registration.close()
    assert registration.exitstatus==0
    proc,url=start()
    try:
        async with AsyncExitStack() as stack:
            pw=await stack.enter_async_context(async_playwright())
            browser=await pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
            stack.push_async_callback(browser.close)
            page=await browser.new_page(viewport={'width':1280,'height':900})
            page.set_default_timeout(8000)
            page.on('dialog',lambda d:asyncio.create_task(d.accept()))
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            await page.goto(url)
            await page.get_by_text('units · 1000 MCP tools',exact=True).wait_for()
            assert not await page.locator('#targets input, #targets select, #chat input[type=checkbox]').count()
            await page.locator('#grant').click()
            await page.locator('#starter').wait_for()
            await page.locator('#metrics').get_by_text('1000',exact=True).wait_for()
            assert '1000' in await page.locator('#metrics').inner_text()
            assert 'origen_ping' in await page.locator('#starter').input_value()
            if len(sys.argv)>1:await page.screenshot(path=str(Path(sys.argv[1])/'studio.png'),full_page=True)
            await page.set_viewport_size({'width':360,'height':840})
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            client=StdioServerParameters(command=shutil.which('node'),args=[str(Path(home)/'OrigenMCP-V64/Core/chatgpt64.mjs')],env=env)
            streams=await stack.enter_async_context(stdio_client(client))
            session=await stack.enter_async_context(ClientSession(*streams))
            await session.initialize()
            async def call(name,args={},error=False):
                r=await session.call_tool('origen_'+name,args)
                assert r.isError==error,name
                return r.structuredContent
            names=[item.name for item in (await session.list_tools()).tools]
            assert 'origen_scene_request' in names and 'origen_editor_request' not in names
            assert (await call('ping'))['editors']==['blender','unity','unreal']
            print('Fresh CHATGPT launcher, 360px layout, automatic tool discovery without tool selectors passed.',flush=True)
            stop(proc)
            assert not (await call('ping'))['enabled']
            proc,url=start()
            await page.goto(url)
            await page.locator('#starter').wait_for()
            assert (await call('ping'))['editors']==['blender','unity','unreal']
            print('Studio closed and reopened. Connection restored automatically. No Codex or account required by the SDK fixture.',flush=True)
            matches=await call('find_tools',{'query':'convert_997'})
            assert matches['servers']==[{'server':'units','tools':1000}] and matches['total']==1
            tool=matches['tools'][0]
            trial=await call('request_tool',dict(route=tool['route'],arguments={'amount':3}))
            await page.locator('#refresh').click()
            await page.locator('#approve-'+trial['id']).click()
            await page.locator('#release-'+trial['id']).click(timeout=17000)
            trial_result=await call('studio_collect',dict(ticket=trial['ticket']))
            assert trial_result['result']['editorText']=='2991'
            print('ChatGPT stdio → Origen → user-paired server. 1,000 tools in five pages, convert_997(3) = 2991. Studio approved and released.',flush=True)
            plan=json.loads((app/'Transit-Plan.json').read_text())
            await call('scene_request',dict(engine='invalid',steps=[dict(op='box',id='B')]),True)
            job=await call('scene_request',plan)
            auth={'ticket':job['ticket']}
            assert (await call('studio_status',auth))['state']=='pending'
            await call('studio_collect',auth,True)
            async def decide(op):
                await page.locator('#refresh').click()
                btn=page.locator('#'+op+'-'+job['id'])
                await btn.click()
                await btn.wait_for(state='detached')
            await decide('approve')
            native=await asyncio.create_subprocess_exec('blender','-b','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',str(root/'tests/native.py'),
             cwd=home,env=env,stdout=-1,stderr=-2)
            out,_=await asyncio.wait_for(native.communicate(),60)
            assert native.returncode==0 and b'ORIGEN PASS' in out,out[-600:]
            await decide('release')
            result=await call('studio_collect',auth)
            assert result['result']['created']==27
            await call('studio_collect',auth,True)
            print('Real Blender created 27 editable objects. Early and duplicate collection denied. Unknown editor blocked.',flush=True)
            await page.select_option('#mode','paste')
            await page.locator('#grant').click()
            await page.locator('#incoming').wait_for()
            assert not (await call('ping'))['enabled']
            await page.click('#searchHub')
            await page.locator('#moreHub').wait_for()
            await page.click('#moreHub')
            await page.locator('#manualResults').filter(has_text='"next": 8').wait_for()
            assert json.loads(await page.locator('#manualResults').text_content())['next']==8
            await page.fill('#incoming',json.dumps(plan))
            await page.click('#validatePlan')
            await page.locator('#reviewPlan').wait_for()
            await page.click('#queuePlan')
            await page.get_by_text('Queued. Review the job below.').wait_for()
            await page.locator('#stopChat').click()
            await page.get_by_text('Access ended.',exact=True).wait_for()
            assert not errors,errors
            assert not (Path(home)/'.codex').exists()
            print('Manual JSON review, transport isolation, local disconnect and zero Codex config passed.')
    finally:
        if proc.isalive():stop(proc)
with tempfile.TemporaryDirectory() as d:asyncio.run(run(d))
