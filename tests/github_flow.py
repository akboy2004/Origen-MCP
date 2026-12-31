"""An extracted build, an offline GitHub fixture, real MCP processes and owner decisions."""
from pathlib import Path
import os,sys,re,shutil,tempfile,pexpect,json
from zipfile import ZipFile
from playwright.sync_api import sync_playwright, expect
root=Path(__file__).resolve().parents[1]
homezip=root/'docs/download/Origen_MCP_V64.zip'
with tempfile.TemporaryDirectory() as d,sync_playwright() as pw:
    with ZipFile(homezip) as z:z.extractall(d)
    app=Path(d)/'Origen_V64'
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    env={'HOME':d,'PATH':os.environ['PATH'],'LANG':'C.UTF-8'}
    def launch():
        proc=pexpect.spawn(shutil.which('node'),['--import',str(root/'tests/github-fixture.mjs'),'origen.mjs','chat'],env=env,cwd=str(app),encoding='utf8',timeout=20)
        proc.expect(r'http://127\.0\.0\.1:\d+/#\w{64}')
        url=proc.match.group()
        proc.expect_exact('Press Enter')
        return proc,url
    def close():
        s.sendline('');s.expect(pexpect.EOF);s.close()
        assert s.exitstatus==0
    s,url=launch()
    try:
        page=browser.new_page(viewport={'width':430,'height':930})
        errors=[]
        def monitor(p):
            p.on('dialog',lambda m:m.accept())
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.set_default_timeout(22000)
        monitor(page)
        page.goto(url)
        expect(page.locator('#studio')).to_have_attribute('href',re.compile('http://127'))
        page.fill('#task','Connect https://github.com/example/length-mcp and use convert_997 on 3.')
        page.click('#github')
        page.wait_for_selector('#wait',timeout=5000)
        with page.expect_popup() as w:page.click('#studio')
        review=w.value
        monitor(review)
        review.set_viewport_size({'width':1000,'height':880})
        review.locator('[id^=inspect-]').click()
        button=review.locator('[id^=install-]')
        button.wait_for()
        parent=Path(d)/'OrigenMCP-V64/GitHubServers'
        assert not parent.exists()
        assert 'example/length-mcp' in review.locator('#jobs').inner_text()
        assert review.locator('[id^=approve-]').count()==0
        if len(sys.argv)>1: review.screenshot(path=sys.argv[1],full_page=True)
        button.click()
        release=review.locator('[id^=release-]')
        release.wait_for()
        assert '1000 compatible tools' in review.locator('#jobs').inner_text(), review.locator('#jobs').inner_text()[-330:]
        assert len(list(parent.glob('*/server.mjs')))==1
        release.click()
        release.wait_for(state='detached')
        page.bring_to_front();page.click('#refresh')
        page.click('#resumeTask')
        page.wait_for_selector('#ask')
        assert 'convert_997 on 3' in page.input_value('#out')
        def reply(req):
            state=page.evaluate('state.id')
            page.fill('#reply',json.dumps({'turn':state,'request':req}))
            page.click('#submit')
            for i in range(100):
                if page.evaluate('state.id')!=state:return
                page.wait_for_timeout(50)
            raise AssertionError(page.locator('#status').inner_text())
        reply({'find':'convert_997'})
        catalog=json.loads(page.input_value('#out').split('tool page: ')[-1])
        assert catalog['total']==1
        reply({'route':catalog['tools'][0]['route'],'arguments':{'amount':3}})
        review.bring_to_front()
        review.locator('[id^=approve-]').click()
        release.click();release.wait_for(state='detached')
        page.bring_to_front();page.click('#refresh')
        expect(page.locator('#out')).to_have_value(re.compile('.*2991.*',re.S))
        assert not errors,errors
        page.close();review.close();close()
        print('PASS public link and task, local review before file creation, install, 1000 tools, continuation and separately approved result 2991.',flush=True)
        s,url=launch()
        page=browser.new_page()
        page.goto(url)
        expect(page.locator('#studio')).to_have_attribute('href',re.compile('http://127'))
        page.fill('#task','List my servers')
        page.click('#build')
        expect(page.locator('#out')).to_have_value(re.compile('.*gh-length-mcp-.*',re.S))
        print('PASS extracted ZIP retained installed MCP on restart, no GitHub login or paid provider.',flush=True)
        close()
    finally:
        browser.close()
        if s.isalive():s.close(force=True)
