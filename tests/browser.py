"""Local-only browser verification of the actual project page and full V64 archive."""
import os, hashlib, functools, json, threading, http.server, sys, io
from zipfile import ZipFile
from pathlib import Path
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parents[1]
dest=Path(sys.argv[1]) if len(sys.argv)>1 else None
if dest: dest.mkdir(parents=True,exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(base/'docs')))
threading.Thread(target=s.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{s.server_port}/'
source=base/'docs'/'download'/'Origen_MCP_V64.zip'
digest=hashlib.sha256(source.read_bytes()).hexdigest()
assert (source.parent/'SHA256SUMS.txt').read_text().split()[0]==digest
errors=[]
widths=[320,360,390,430,600,768,880,900,1024,1280,1440,1585]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    page=b.new_page(reduced_motion='reduce',accept_downloads=True,has_touch=True)
    page.set_default_timeout(6500)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
    page.on('request',lambda r:errors.append(r.url) if not r.url.startswith((url,'blob:','data:')) else None)
    page.goto(url)
    page.evaluate('document.fonts.ready')
    def size(w,h):
        page.set_viewport_size(dict(width=w,height=h))
        page.wait_for_timeout(160)
    def snap(name):
        if dest: page.screenshot(path=str(dest/(name+'.png')))
    def download(selector):
        with page.expect_download() as d:page.locator(selector).click()
        return d.value.path().read_bytes()
    print('Chromium',b.version)
    assert page.locator('#pause').get_attribute('data-paused')=='true'
    for w in widths:
        size(w, 844 if w<900 else 920)
        for theme in ['dark','light']:
            if page.locator('html').get_attribute('data-theme')!=theme:page.locator('.theme').click()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,theme)
            assert page.evaluate("Array.from(document.querySelectorAll('.actions a')).every(e=>e.scrollWidth<=e.clientWidth+2)"),w
            assert page.locator('nav').is_visible()==(w>880)
    print('Both themes: no horizontal page or hero button overflow at',widths)
    page.reload()
    assert page.locator('html').get_attribute('data-theme')=='light'
    assert page.evaluate("Array.from(document.querySelectorAll('a[href^=\"#\"]')).every(a=>document.querySelector(a.hash))")
    assert page.evaluate("Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)")
    size(390,844)
    page.locator('#menu').tap();page.locator('nav a[href="#docs"]').tap()
    assert page.url.endswith('#docs') and not page.locator('nav').is_visible()
    page.locator('.brand').first.click()
    page.locator('#menu').tap();page.keyboard.press('Escape')
    assert not page.locator('nav').is_visible()
    page.locator('.theme').tap()
    size(1585,992)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_timeout(180)
    for w,h in [(1585,992),(390,844)]:
        size(w,h)
        for theme in ['dark','light']:
            if page.locator('html').get_attribute('data-theme')!=theme:page.locator('.theme').click()
            page.wait_for_timeout(220)
            snap(f'{theme}-{w}')
    size(1440,960)
    page.locator('.theme').click()
    page.locator('#pause').click()
    assert page.locator('#pause').get_attribute('data-paused')=='true'
    page.wait_for_timeout(180)
    p1=page.locator('#assembly').screenshot()
    box=page.locator('#assembly').bounding_box()
    page.mouse.move(box['x']+250,box['y']+250)
    page.mouse.down()
    page.mouse.move(box['x']+380,box['y']+250,steps=3)
    page.mouse.up()
    page.wait_for_timeout(160)
    assert p1!=page.locator('#assembly').screenshot()
    page.locator('#reset').click()
    page.locator('#assembly').press('ArrowRight');page.wait_for_timeout(180)
    assert p1!=page.locator('#assembly').screenshot()
    page.locator('#reset').click();page.wait_for_timeout(150)
    page.locator('#collapse').click();page.wait_for_timeout(900)
    assert page.locator('#collapse').inner_text()=='Expand'
    assert p1!=page.locator('#assembly').screenshot()
    page.locator('#collapse').click()
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_timeout(180)
    for selector in ['.header-download','.actions .main','#docs .main']:
        raw=download(selector)
        assert hashlib.sha256(raw).hexdigest()==digest
        with ZipFile(io.BytesIO(raw)) as z:
            assert z.testzip() is None and len(z.namelist())==sum(p.is_file() for p in (base/'Origen_V64').rglob('*'))
    print('Three full ZIP downloads passed. SHA-256',digest)
    page.locator('nav a[href="#workflow"]').click()
    page.wait_for_timeout(300)
    snap('workflow')
    page.locator('#photo').click()
    assert page.locator('dialog').is_visible()
    page.keyboard.press('Escape')
    assert not page.locator('dialog').is_visible()
    page.locator('#file').set_input_files(str(source))
    page.wait_for_function("document.querySelector('#verdict').textContent.includes('matches')")
    bad=bytearray(source.read_bytes());bad[250]^=1
    page.locator('#file').set_input_files({'name':'different.zip','mimeType':'application/zip','buffer':bytes(bad)})
    page.wait_for_function("document.querySelector('#verdict').textContent.includes('differs')")
    print('Pointer drag, native render dialog, ZIP match and same-size mismatch passed.')
    page.locator('#wire').click();page.locator('#wire').click()
    page.locator('#inspect').click()
    assert page.locator('tbody tr').count()==27
    page.locator('#approve').click()
    assert download('#planSave')==(base/'Origen_V64'/'Transit-Plan.json').read_bytes()
    gltf=download('#save')
    assert len(json.loads(gltf)['nodes'])==27
    if dest:(dest/'Transit.gltf').write_bytes(gltf)
    page.locator('#export .back').click()
    size(360,800)
    page.locator('#numbers button').last.tap();page.locator('#accents button').last.tap()
    page.locator('#inspect').tap()
    assert page.locator('tbody tr').count()==43
    page.locator('#review .back').tap()
    page.locator('#numbers button').first.tap();page.locator('#inspect').tap()
    assert page.locator('tbody tr').count()==11
    page.locator('#approve').tap()
    assert len(json.loads(download('#save'))['nodes'])==11
    for d in page.locator('summary').all(): d.tap()
    assert page.locator('details[open]').count()==9
    assert page.locator('details[open] a[href="license.txt"]').count()==1
    assert page.locator('a[href="https://github.com/akboy2004/Origen-MCP"]').count()>=1
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors,errors
    print('Menu, anchors, persisted theme, motion, keyboard rotation, collapse, full downloads, JSON, glTF, 1/3/5 gate layouts and FAQ passed. No page errors or external requests.')
    b.close()
s.shutdown()
