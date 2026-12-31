"""Test the delivered ZIP with no accounts, no ngrok, no external HTTP and no Codex config."""
from pathlib import Path
import os, tempfile, pexpect, shutil, zipfile
from playwright.sync_api import expect, sync_playwright
release=Path(__file__).resolve().parents[1]/'docs/download/Origen_MCP_V64.zip'
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    test=Path(tmp)
    with zipfile.ZipFile(release) as z:
        z.extractall(test)
    app=test/'Origen_V64'
    assert 'free.mjs" fixed' in (app/'FIXED.cmd').read_text()
    assert 'free.mjs"' in (app/'FREE.cmd').read_text()
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':360,'height':840})
    page.set_default_timeout(5000)
    errors=[]
    page.on('request',lambda r:errors.append('external') if not r.url.startswith('http://127.0.0.1:') else None)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda d:d.accept())
    def start(fixed=False, switch=None):
        s=pexpect.spawn(shutil.which('node'),['free.mjs']+(['fixed'] if fixed else []),cwd=str(app),env={'HOME':tmp,'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'},encoding='utf-8',timeout=25)
        if switch is not None:
            s.expect_exact('Type SWITCH');s.sendline(switch)
            if not switch:
                s.expect(pexpect.EOF);s.close();assert s.exitstatus==0;return
        s.expect(r'http://127\.0\.0\.1:\d+/\?chat#[a-f0-9]{64}');addr=s.match.group()
        s.expect_exact('Press Enter');page.goto(addr)
        return s
    def stop(s):
        page.goto('about:blank');s.sendline('');s.expect(pexpect.EOF);s.close();assert s.exitstatus==0
    s=start()
    page.locator('#incoming').wait_for()
    assert page.locator('#mode').input_value()=='paste'
    page.fill('#incoming',(app/'Transit-Plan.json').read_text())
    page.click('#validatePlan');page.locator('#reviewPlan').wait_for();page.click('#queuePlan')
    expect(page.locator("#pasteFeedback")).to_contain_text("Queued")
    stop(s)
    s=start(True)
    page.locator('#targets p').first.wait_for()
    assert not page.is_visible('#starter')
    page.select_option('#mode','https');page.click('#grant');page.locator('#starter').wait_for()
    stop(s)
    start(switch='')
    s=start(True);page.locator('#starter').wait_for()
    assert page.locator('#mode').input_value()=='https'
    stop(s)
    s=start(switch='SWITCH');page.locator('#incoming').wait_for();stop(s)
    assert not errors and not (test/'.codex').exists()
    browser.close()
    print('PASS ZIP launch, manual paste, review queue, approved HTTPS restoration, cancellation, explicit switch. No external browser requests or Codex config.')
