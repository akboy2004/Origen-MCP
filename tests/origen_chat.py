"""Exercise the complete local handoff, including a real stdio tool and Studio. Synthetic cloud reply only."""
import tempfile,os,shutil,pexpect,json,subprocess,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from zipfile import ZipFile
root=Path(__file__).resolve().parents[1]
target=root/'docs/download/Origen_MCP_V64.zip'
def run(browser,tmp):
    home=Path(tmp)
    with ZipFile(target) as z:z.extractall(home)
    env=dict(HOME=tmp,PATH='/usr/bin:/bin',LANG='C.UTF-8')
    app=home/'Origen_V64'
    node=shutil.which('node')
    def launch(cmd):
        return pexpect.spawn(node,['origen.mjs',cmd],cwd=str(app),env=env,encoding='utf8',timeout=25)
    def stop(s):
        s.sendline('');s.expect(pexpect.EOF);s.close()
        assert not s.exitstatus,s.exitstatus
    proc=launch('connect')
    for prompt,answer in [('A add','A'),('Short unique','units'),('MCP URL',node),('Arguments as',json.dumps([str(root/'tests/hub-server.mjs')])),('Type CONNECT','CONNECT')]:
        proc.expect_exact(prompt);proc.sendline(answer)
    proc.expect_exact('Saved.');proc.expect(pexpect.EOF);proc.close()
    s=launch('chat')
    try:
        s.expect(r'http://127\.0\.0\.1:\d+/#\w{64}')
        url=s.match.group()
        s.expect('Press Enter')
        page=browser.new_page(viewport={'width':1250,'height':860},permissions=['clipboard-read','clipboard-write'])
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:errors.append('External request') if not r.url.startswith('http://127.0.0.1:') else None)
        page.set_default_timeout(5000)
        def wait(expr):
            for _ in range(120):
                if page.evaluate(expr):return
                page.wait_for_timeout(50)
            raise AssertionError('Unexpected state '+page.locator('#status').inner_text())
        page.goto(url)
        wait("document.getElementById('studio').hasAttribute('href')")
        assert page.request.get(url.split('#')[0]+'state').status==401
        page.fill('#task','Please use convert_997 on the number 3')
        page.click('#build');page.wait_for_selector('#out')
        def state():return page.evaluate('({id:state.id,phase:state.phase,text:state.text})')
        assert '"tools":1000' in state()['text']
        assert url not in state()['text']
        page.click('#copy')
        wait('document.getElementById("copy").textContent.includes("Copied")')
        assert page.evaluate('navigator.clipboard.readText()')==state()['text']
        page.set_viewport_size({'width':360,'height':800})
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        def reply(val,turn=None):
            page.fill('#reply',json.dumps({'turn':turn or state()['id'],'request':val}))
            page.click('#submit')
        old=state()['id']
        reply([{},{}])
        wait("document.getElementById('status').textContent.includes('Check the current')")
        assert state()['id']==old
        reply({'find':'convert_997'})
        wait('state.id!=='+json.dumps(old))
        current=state()
        catalog=json.loads(current['text'].split('tool page: ')[-1])
        assert len(catalog['tools'])==1 and catalog['tools'][0]['tool']=='convert_997'
        data={'route':catalog['tools'][0]['route'],'arguments':{'amount':3}}
        reply(data,old)
        wait("document.getElementById('status').textContent.includes('Check the current')")
        assert state()['phase']=='ask'
        reply(data)
        page.wait_for_selector('#wait')
        assert state()['phase']=='waiting'
        print('PASS manual chat → Origen MCP, 1,000 tools, search, array rejection, stale message rejected, single queued call.',flush=True)
        with page.expect_popup() as w: page.click('#studio')
        review=w.value
        review.on('dialog',lambda d:d.accept())
        review.set_default_timeout(10000)
        review.locator('[id^=approve-]').first.wait_for()
        assert review.locator('[id^=approve-]').count()==1
        attempt="""import {Studio} from './Core/studio61.mjs';import {locations} from './Core/install61.mjs';
const q=new Studio(locations().queue);
let denied=false;try{q.call('origen_scene_request',{engine:'blender',steps:[{op:'box',id:'Bad'}]})}catch{denied=true}
if(!denied||q.overview().length!==1)throw Error('Expected only one open request');q.close();"""
        subprocess.run([node,'--input-type=module','-e',attempt],env=env,cwd=app,check=True)
        review.locator('[id^=approve-]').click()
        review.locator('[id^=release-]').click(timeout=25000)
        review.locator('[id^=release-]').wait_for(state='detached')
        page.bring_to_front();page.click('#refresh');wait("state.phase==='result'")
        assert '2991' in state()['text'] and 'ticket' not in state()['text'] and not errors
        print('PASS other client blocked while pending. Scripted Studio approval, actual MCP result 2991, share and collection. No external browser traffic.')
        page.click('#reset');page.wait_for_selector('#task')
        page.fill('#task','Add an orange cube in Blender')
        page.click('#build');page.wait_for_selector('#out')
        reply({'engine':'blender','steps':[{'op':'box','id':'Test','rgb':'ff6000'}]})
        page.wait_for_selector('#wait')
        page.on('dialog',lambda d:d.accept())
        page.click('#cancel');page.wait_for_selector('#task')
        print('PASS second task after completion, cancellation, 360px rendering and no Codex config.')
        assert not (home/'.codex').exists()
        page.close();review.close()
        stop(s)
        env['ORIGEN_CHAT_MODEL']='gemini-test'
        env['GEMINI_API_KEY']='test-key-placeholder'
        s=pexpect.spawn(node,['--import',str(root/'tests/provider-fixture.mjs'),'origen.mjs','ai'],cwd=str(app),env=env,encoding='utf8',timeout=25)
        s.expect(r'http://127\.0\.0\.1:\d+/#\w{64}')
        link=s.match.group()
        s.expect('Press Enter')
        page=browser.new_page(viewport={'width':830,'height':950})
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('dialog',lambda d:d.accept())
        page.goto(link)
        wait("document.getElementById('intro').textContent.includes('Google / gemini-test')")
        page.fill('#task','Use convert_997 to convert the number 3.')
        page.click('#build')
        page.wait_for_selector('#generate')
        previous=state()['id']
        page.click('#generate')
        wait('state.id!=='+json.dumps(previous))
        assert 'convert_997' in state()['text'] and 'test-key-placeholder' not in page.evaluate('JSON.stringify(state)')
        if len(sys.argv)>1:page.screenshot(path=sys.argv[1],full_page=True)
        page.click('#generate');page.wait_for_selector('#wait',timeout=6000)
        with page.expect_popup() as w:page.click('#studio')
        review=w.value
        review.on('dialog',lambda d:d.accept())
        review.locator('[id^=approve-]').first.wait_for()
        assert review.locator('[id^=approve-]').count()==1
        review.locator('[id^=approve-]').click()
        review.locator('[id^=release-]').click(timeout=25000)
        review.locator('[id^=release-]').wait_for(state='detached')
        page.bring_to_front();page.click('#refresh');wait("state.phase==='result'")
        assert '2991' in state()['text']
        page.fill('#out','Edited for sharing. The result is 2991.')
        page.click('#generate')
        page.wait_for_selector('#summary',timeout=5000)
        assert page.input_value('#summary')=='Received edited result.' and not errors
        page.close();review.close()
        stop(s)
        print('PASS optional cloud chat with simulated Gemini API, 2 reviewed sends, real local MCP channel, approval, 2991 and edited summary.',flush=True)
        s=launch('export');s.expect_exact('Private client settings exported');s.expect(pexpect.EOF);s.close()
        assert next(home.glob('Origen-V64-exports-*/claude.json')).exists()
        s=launch('chat');s.expect('Web chat helper');s.expect('Press Enter')
        print('PASS settings export, closing and reopening with the same private install.')
        stop(s)
    finally:
        if s.isalive():stop(s)
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    run(browser,tmp);browser.close()
