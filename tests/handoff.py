"""Three independent SDK clients, one disposable Studio and actual Chromium UI."""
import asyncio, json, os, tempfile, sys, shutil
from pathlib import Path
from contextlib import AsyncExitStack
from playwright.async_api import async_playwright
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
ROOT=Path(__file__).resolve().parents[1]
app=ROOT/'Origen_V64'
async def run(home):
    env=dict(HOME=home,CODEX_HOME=home+'/client',PATH=os.environ['PATH'])
    process=await asyncio.create_subprocess_exec('node','--input-type=module','-e',"""
        import {locations,stageInstall} from './Core/install61.mjs';
        import {Studio} from './Core/studio61.mjs';
        import {startPanel} from './Core/panel61.mjs';
        const site=locations();await stageInstall(site);
        const q=new Studio(site.queue);const panel=await startPanel(q);
        console.log(panel.url);process.stdin.once('data',async()=>{await panel.close();q.close();process.exit(0);});
    """,cwd=app,env=env,stdin=-1,stdout=-1)
    try:
        url=(await asyncio.wait_for(process.stdout.readline(),30)).decode().strip()
        assert url.startswith('http://127.0.0.1:')
        async with AsyncExitStack() as stack:
            async def client():
                params=StdioServerParameters(command=shutil.which('node'),args=[str(Path(home,'OrigenMCP-V64/Core/desktop64.mjs'))],env=env,cwd=home)
                streams=await stack.enter_async_context(stdio_client(params))
                session=await stack.enter_async_context(ClientSession(*streams))
                await session.initialize()
                async def call(action,error=False,**args):
                    r=await session.call_tool('origen_project_'+action,dict(project='transit',**args))
                    assert r.isError==error,action
                    return r.structuredContent
                return call
            a=await client();b=await client();c=await client()
            pw=await stack.enter_async_context(async_playwright())
            browser=await pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
            stack.push_async_callback(browser.close)
            page=await browser.new_page(viewport={'width':1180,'height':870})
            page.set_default_timeout(6500)
            page.on('dialog',lambda dialog:asyncio.create_task(dialog.accept()))
            await page.goto(url)
            async def action(code,op):
                await page.locator('#refresh').click()
                loc=page.locator('#'+op+'-'+code);await loc.wait_for()
                await loc.click();await loc.wait_for(state='detached')
            r=await a('open',client='Client A')
            assert (await a('read'))['state']=='pending'
            await action(r['code'],'open')
            assert (await a('read'))['revision']==0
            r=await a('save',revision=0,summary='Transit station in Blender',completed=['Create 27 parts'],pending=['Measure gate spacing','Inspect warm strip lights'],decisions=['Use the orange palette'])
            await action(r['code'],'save')
            await c('read',error=True)
            req=await b('open',client='Client B')
            await page.locator('#refresh').click()
            await page.locator('#open-'+req['code']).wait_for()
            assert await page.get_by_text('Measure gate spacing',exact=False).count()
            if len(sys.argv)>1:
                # Studio permissions expire with this temporary process. No URLs in screenshots.
                await page.screenshot(path=str(Path(sys.argv[1])/'handoff.png'),full_page=True)
            await page.set_viewport_size({'width':360,'height':810})
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await action(req['code'],'open')
            assert (await b('read',waitSeconds=1))['next']=='Measure gate spacing'
            await a('read',error=True)
            await c('read',error=True)
            assert len((await b('history'))['revisions'])==1
            await page.get_by_text('Revoke',exact=True).click()
            await page.get_by_text('Revoke',exact=True).wait_for(state='detached')
            await b('read',error=True)
            print('PASS 3 independent stdio processes. Studio reviewed revision 1. B resumed, A and C denied. Revoke passed. Chromium desktop and 360px.')
    finally:
        if process.returncode is None:
            process.stdin.write(b'close\n')
            await asyncio.wait_for(process.wait(),10)
with tempfile.TemporaryDirectory() as tmp:asyncio.run(run(tmp))
