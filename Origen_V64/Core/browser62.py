"""Playwright Studio checks. Private loopback, synthetic projects, no user browser profile."""
import sys, json, os, pathlib, shutil, subprocess, tempfile
from playwright.sync_api import sync_playwright, expect
ROOT=pathlib.Path(__file__).resolve().parent
source="""
import {Studio} from './studio61.mjs';
import {startPanel} from './panel61.mjs';
const q=new Studio(process.argv[1],{create:true});
const p=await startPanel(q);
const j=q.call('origen_scene_request',{engine:'blender',steps:Array.from({length:32},(_,i)=>({op:'box',id:'PrivateStudy'+i,position_mm:[i*300,0,0]}))});
console.log(JSON.stringify([p.url,j.info.ticket]));
for await (const msg of process.stdin){
 if(String(msg).trim()==='finish')q.complete(q.claim('blender'),{status:'applied',created:32});
 else if(String(msg).trim()==='new')q.call('origen_scene_request',{engine:'unity',steps:[{op:'box',id:'A'}]});
 console.log('ok');
}
await p.close();q.close();
"""
with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
    proc=subprocess.Popen([shutil.which('node'),'--input-type=module','-e',source,d],cwd=ROOT,
        stdin=-1,stdout=-1,text=True)
    def send(msg):
        proc.stdin.write(msg+'\n')
        proc.stdin.flush()
        assert proc.stdout.readline().strip()=='ok'
    try:
        url,ticket=json.loads(proc.stdout.readline())
        key=url.split('#')[1]
        engine=sys.argv[1] if len(sys.argv)>1 else 'chromium'
        if engine not in ('chromium','firefox','webkit'):
            raise ValueError('Choose a supported Playwright browser')
        browser=getattr(pw,engine).launch(executable_path=shutil.which('chromium') if engine=='chromium' else None)
        version=browser.version
        ctx=browser.new_context(accept_downloads=True)
        errors=[]
        def new():
            tab=ctx.new_page()
            tab.on('pageerror',lambda e:errors.append(type(e).__name__))
            tab.on('dialog',lambda dlg:dlg.accept())
            tab.goto(url)
            expect(tab.get_by_role('button',name='Approve plan').first).to_be_visible()
            assert '#' not in tab.url and key not in tab.content() and ticket not in tab.content()
            return tab
        page=new()
        for width in [320,375,768,1440]:
            page.set_viewport_size(dict(width=width,height=900))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            expect(page.get_by_role('region',name='Requests')).to_be_visible()
        assert page.locator('pre').evaluate('(e)=>e.scrollHeight>e.clientHeight')
        page.locator('pre').focus()
        page.keyboard.press('End')
        for _ in range(50):
            if page.locator('pre').evaluate('e=>e.scrollTop>20'):
                break
            page.wait_for_timeout(30)
        else:
            raise AssertionError('Keyboard scrolling did not move the plan')
        send('new')
        page.evaluate('document.querySelector("#refresh").click()')
        expect(page.locator('pre')).to_have_count(2)
        expect(page.locator('pre').last).to_be_focused()
        assert page.locator('pre').last.evaluate('e=>e.scrollTop>0')
        # Chromium does not automatically background a headless tab. Dispatch a controlled lifecycle event.
        page.evaluate("Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))")
        expect(page.locator('#jobs article')).to_have_count(0)
        page.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))")
        expect(page.locator('article')).to_have_count(2)
        with page.expect_download() as info:page.locator('#snapshot').click()
        saved=info.value.path()
        report=saved.read_text()
        assert all(v not in report for v in [key,ticket,'PrivateStudy','<script','<button'])
        offline=ctx.new_page()
        ctx.set_offline(True)
        offline.set_content(report)
        expect(offline.get_by_role('heading',name='Offline status')).to_be_visible()
        ctx.set_offline(False)
        offline.close()
        # Freeze polling in the second tab only, to exercise a genuinely stale decision.
        ctx.add_init_script('window.setInterval=()=>0')
        second=new()
        button=page.get_by_role('button',name='Approve plan').last
        button.focus()
        page.keyboard.press('Enter')
        expect(page.get_by_text('approved',exact=True)).to_be_visible()
        # A second operator with stale data cannot repeat a decision.
        with second.expect_response('**/decision') as r:
            second.get_by_role('button',name='Approve plan').last.click()
        assert r.value.status==409
        second.close()
        send('finish')
        page.locator('#refresh').click()
        expect(page.get_by_role('button',name='Share result')).to_be_visible()
        def lost(r):
            upstream=r.fetch(max_retries=0)
            assert upstream.ok
            r.abort()
        page.route('**/decision',lost)
        page.get_by_role('button',name='Share result').click()
        expect(page.get_by_text('released',exact=True)).to_be_visible()
        expect(page.locator('#message')).to_contain_text('could not be confirmed')
        page.reload()
        expect(page.locator('#connection')).to_have_text('Offline')
        assert not errors
        browser.close()
        print(json.dumps(dict(engine=engine,version=version,widths=[320,375,768,1440],keyboard=True,role_checks=True,
            offline_download=True,stale_session=True,multi_client_409=True,loss_after_release=True,
            long_plan=32,visibility_event='simulated',native_screen_reader=False)))
    finally:
        proc.stdin.close()
        proc.wait(timeout=10)
