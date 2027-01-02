"""Full archive, separate local profile, Chromium, real stdio and offline GitHub."""
from pathlib import Path
import json,os,pexpect,re,shutil,sys,tempfile
from zipfile import ZipFile
from playwright.sync_api import sync_playwright,expect

root=Path(__file__).resolve().parents[1]
dest=Path(sys.argv[1]) if len(sys.argv)>1 else None
if dest: dest.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as home,sync_playwright() as pw:
    with ZipFile(root/'docs/download/Origen_MCP_V64.zip') as z:z.extractall(home)
    app=Path(home)/'Origen_V64'
    node=shutil.which('node')
    env={'HOME':home,'PATH':os.environ['PATH'],'LANG':'C.UTF-8'}
    def launch():
        proc=pexpect.spawn(node,['--import',str(root/'tests/github-fixture.mjs'),'origen.mjs','chat'],cwd=str(app),env=env,encoding='utf8',timeout=30)
        proc.expect(r'http://127\.0\.0\.1:\d+/[^\s]*#\w{64}')
        url=proc.match.group()
        proc.expect('Press Enter')
        p.goto(url)
        expect(p.locator('#addMcp')).to_have_attribute('href',re.compile(r'/servers#\w{64}'))
        return proc,p.locator('#addMcp').get_attribute('href')
    def stop():
        proc.sendline('')
        proc.expect(pexpect.EOF)
        proc.close()
        assert proc.exitstatus==0
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    p=b.new_page(viewport={'width':1366,'height':855})
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('request',lambda r:errors.append('External request') if not r.url.startswith('http://127.0.0.1:') else None)
    p.on('dialog',lambda dlg:dlg.accept())
    p.set_default_timeout(18000)
    def snap(name):
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        if dest:p.screenshot(path=dest/(name+'.png'),full_page=True)
    def submit(text):
        p.fill('#source',text)
        p.click('#preview')
    def confirm():
        expect(p.locator('#confirm')).to_be_visible(timeout=10000)
        p.click('#confirm')
        expect(p.locator('#done')).to_be_visible(timeout=25000)
    proc,url=launch()
    try:
        p.goto(url)
        expect(p.locator('#empty')).to_be_visible()
        assert p.url.endswith('/servers')
        assert p.request.get(p.url+'/list').status==401
        snap('start')
        submit('https://example.com/mcp?key=test')
        expect(p.locator('#message')).to_contain_text('without a username')
        submit('https://example.com/mcp')
        expect(p.locator('#details')).to_contain_text('example.com')
        p.click('#back')
        config=json.dumps({'mcpServers':{'calculator':{'command':'node','args':[str(root/'tests/hub-server.mjs')]}}})
        submit(config)
        expect(p.locator('#details')).to_contain_text('calculator')
        expect(p.locator('#empty')).to_be_visible()
        confirm()
        expect(p.locator('#result')).to_contain_text('1000 tools')
        p.get_by_text('View tools',exact=True).click()
        p.locator('.tools input').fill('convert_997')
        expect(p.locator('.tools li')).to_have_count(1)
        expect(p.locator('.tools li')).to_have_text('convert_997')
        p.click('#another')
        submit(config)
        expect(p.locator('#message')).to_contain_text('Already saved')
        submit('https://github.com/example/length-mcp')
        expect(p.locator('#details')).to_contain_text('Standalone Node.js')
        assert not (Path(home)/'OrigenMCP-V64/GitHubServers').exists()
        confirm()
        expect(p.locator('#totals')).to_contain_text('2 saved')
        expect(p.locator('#totals')).to_contain_text('2000 tools')
        print('PASS preview, exact local approval, 1,000 tools, search, duplicate handling, GitHub and two saved servers.',flush=True)
        p.click('#continue')
        expect(p.locator('#addMcp')).to_have_attribute('href',url)
        p.fill('#task','List all saved servers')
        p.click('#build')
        expect(p.locator('#out')).to_have_value(re.compile('calculator.*gh-length-mcp',re.S))
        stop()
        proc,url=launch()
        p.goto(url)
        expect(p.locator('#totals')).to_contain_text('2000 tools')
        snap('saved')
        for w in [320,390,768]:
            p.set_viewport_size({'width':w,'height':844})
            snap('screen-'+str(w))
        p.locator('.remove').first.click()
        expect(p.locator('#totals')).to_contain_text('1 saved')
        expect(p.locator('#totals')).to_contain_text('1000 tools')
        assert not errors,errors
        print('PASS continue in chat, saved connections after relaunch, disconnect and mobile layouts.')
        stop()
    except Exception:
        print('Status:',p.locator('#message').text_content(timeout=1500) if p.locator('#message').count() else 'See page',errors,flush=True)
        if dest:p.screenshot(path=dest/'failure.png',full_page=True)
        raise
    finally:
        if proc.isalive():proc.close(force=True)
        b.close()
