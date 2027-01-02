"""Validate the public guide against the full V64 ZIP without connecting to real accounts."""
import os, json, re, subprocess, hashlib, http.server, threading, functools,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
docs=root/'docs'
app=root/'Origen_V64'
dest=Path(sys.argv[1]) if len(sys.argv)>1 else None
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(docs)))
threading.Thread(target=s.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{s.server_port}/'
errors=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page(reduced_motion='reduce',permissions=['clipboard-write','clipboard-read'])
    page.set_default_timeout(6500)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
    page.goto(url)
    page.locator('#docs .guide-link').first.click()
    page.wait_for_url('**/connect.html')
    page.evaluate('document.fonts.ready')
    assert page.locator('section').count()==15 and page.locator('#tools code').count()==26
    assert page.locator('pre[data-kind="Expected SHA-256"]').text_content()==hashlib.sha256((docs/'download/Origen_MCP_V64.zip').read_bytes()).hexdigest()
    assert page.locator('#hub pre[data-run=hub]').text_content()=='.\\HUB.cmd'
    assert page.evaluate("Array.from(document.querySelectorAll('a[href^=\"#\"]')).every(a=>document.querySelector(a.hash))")
    assert 'Enable selected tools' not in page.locator('body').text_content()
    page.locator('[data-method=paste]').click()
    assert page.locator('#paste').is_visible() and not page.locator('#direct').is_visible()
    page.locator('[data-method=direct]').click()
    assert page.locator('#direct').is_visible() and not page.locator('#paste').is_visible()
    for a in page.locator('[download]').all():
        with page.expect_download() as f:a.click()
        assert f.value.path().read_bytes()==(docs/'download/Origen_MCP_V64.zip').read_bytes()
    page.evaluate('scrollTo(0,0)')
    for pre in page.locator('pre[data-run]').all():
        launcher=app/pre.text_content()[2:]
        assert launcher.is_file() and ('launch61.mjs" '+pre.get_attribute('data-run')) in launcher.read_text()
    page.locator('#install .snippet button').first.click()
    assert page.evaluate('navigator.clipboard.readText()')=='node --version'
    for sec in page.locator('details').all():sec.evaluate('d=>d.open=true')
    assert 'CONNECT' in page.locator('.terminal-example').inner_text()
    assert '/mcp' in page.locator('.terminal-commands').inner_text()
    assert 'Open the private link' not in page.locator('#hub').inner_text().split('Optional')[0]
    requests=[]
    for engine in ['unity','unreal','blender']:
        page.locator('[data-engine='+engine+']').click()
        plan=json.loads(page.locator('#arguments').text_content())
        assert plan['engine']==engine and len(plan['steps'])==2
        assert json.loads(page.locator('#firstPrompt').text_content().split('\n')[-1])==plan
        assert page.locator('#editor [data-for='+engine+']').is_visible()
        requests.append(plan)
    subprocess.run(['node','--input-type=module','-e',"""
      import {normalize} from './Origen_V64/Core/studio61.mjs';
      import {studioTools} from './Origen_V64/Core/studio61.mjs';
      import {checkSchema} from './Origen_V64/Core/origen-mcp/src/policy.mjs';
      for(const p of JSON.parse(process.argv[1])){
        checkSchema(studioTools.find(t=>t.name==='origen_scene_request').inputSchema,p);normalize(p);
      }
    """,json.dumps(requests)],cwd=root,check=True)
    print('Three editor requests passed V64 schema and normalization. Windows launchers, clipboard, full archive and digest matched.')
    assert page.locator('html').get_attribute('lang')=='en'
    assert page.locator('[data-hi],#language').count()==0
    assert (root/'LICENSE').read_bytes()==(app/'LICENSE.txt').read_bytes()==(docs/'license.txt').read_bytes()
    for osname in ['windows','linux']:
        page.locator('#'+osname).click()
        assert ('node origen.mjs mcp' if osname=='linux' else '.\\ORIGEN.cmd mcp') in page.locator('#hub pre[data-cmd]').all_text_contents()
        assert (app/'ADD_MCP.cmd').is_file() and 'ADD_MCP.cmd' in page.locator('#hub').inner_text()
        commands=page.locator('pre[data-run]').all_text_contents()
        assert ('node Core/launch61.mjs quick' if osname=='linux' else '.\\CONNECT.cmd') in commands
        quick=page.locator('#chatgpt pre[data-cmd]').all_text_contents()
        for cmd in ('connect','chat','ai','setup-cloud','cloudflare','enroll'):
            assert ('node origen.mjs ' if osname=='linux' else '.\\ORIGEN.cmd ')+cmd in quick,quick
        for topic in ['paste','cloudflare','claude','api','direct']:
            page.locator('.routes a[href="#'+topic+'"]').click()
            page.wait_for_selector('#'+topic+' h3')
            assert page.locator('[data-method][aria-pressed="true"]').get_attribute('data-method')==topic
            assert page.locator('#chatgpt > div[id]:visible').count()==1
            for width in [320,390,768,960,1024,1440]:
                page.set_viewport_size(dict(width=width,height=900))
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), (width,osname,topic)
                assert page.evaluate("document.querySelector('.routes').getBoundingClientRect().bottom < document.querySelector('.manual').getBoundingClientRect().top"),(width,osname,topic)
        if dest:
            page.evaluate("document.querySelector('#feedback').textContent=''")
            page.evaluate('scrollTo(0,0)')
            page.wait_for_timeout(180)
            if osname=='windows':page.screenshot(path=str(dest/'guide.png'))
            if osname=='linux':
                page.set_viewport_size(dict(width=390,height=844))
                page.locator('.theme').click()
                page.locator('#jump').select_option(value='chatgpt')
                page.wait_for_timeout(120)
                page.screenshot(path=str(dest/'guide-mobile.png'))
    page.locator('[data-method="cloudflare"]').click()
    page.reload()
    assert page.locator('#linux').get_attribute('aria-pressed')=='true'
    assert page.locator('html').get_attribute('lang')=='en'
    assert page.locator('#cloudflare').is_visible()
    assert not errors,errors
    print('English guide, five connection modes and two operating systems at 320, 390, 768, 960, 1024 and 1440 px passed, including preference persistence.')
    browser.close()
s.shutdown()
