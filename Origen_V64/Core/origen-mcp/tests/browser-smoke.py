"""Optional browser smoke test. Requires Python Playwright and local Chromium.
Run from repository root: python tests/browser-smoke.py
Set CHROMIUM_PATH to an installed Chromium executable if needed.
"""
import json, os, pathlib, subprocess, tempfile, time, shutil
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parents[1]
NODE=shutil.which('node')
ENTRY=ROOT/'src/cli.mjs'
with tempfile.TemporaryDirectory() as d:
    cfg=pathlib.Path(d)/'config.json'
    config={'servers':[{'id':'synthetic','enabled':True,'transport':'stdio','command':NODE,'args':[str(ROOT/'tests/fixture.mjs'),'browser'],'tools':{'echo':'read','write':'approve'}}], 'dashboard':{'port':0}}
    cfg.write_text(json.dumps(config))
    discovered=json.loads(subprocess.check_output([NODE,str(ENTRY),'discover','--config',str(cfg)],text=True))
    config['servers'][0]['pins']={t['upstream']:t['fingerprint'] for t in discovered[0]['tools'] if t['mode']!='deny'}
    cfg.write_text(json.dumps(config))
    proc=subprocess.Popen([NODE,str(ENTRY),'serve','--config',str(cfg)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
    def send(i,method,params=None):
        m={'jsonrpc':'2.0','method':method}
        if i is not None:m['id']=i
        if params is not None:m['params']=params
        proc.stdin.write(json.dumps(m)+'\n');proc.stdin.flush()
    def result(i):
        while True:
            line=proc.stdout.readline()
            if not line:raise RuntimeError('Gateway exited unexpectedly')
            m=json.loads(line)
            if m.get('id')==i:return m['result']
    try:
        url=proc.stderr.readline().strip().split('private URL): ',1)[1]
        send(1,'initialize',{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'browser-smoke','version':'1'}});result(1)
        send(None,'notifications/initialized');send(2,'tools/list',{});tools=result(2)['tools'];write=next(t['name'] for t in tools if '__write_' in t['name'])
        with sync_playwright() as p:
            chromium_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('google-chrome')
            browser=p.chromium.launch(executable_path=chromium_path,args=['--no-sandbox'] if os.environ.get('ORIGEN_TEST_NO_SANDBOX')=='1' else [])
            page=browser.new_page(viewport={'width':1280,'height':1000});errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
            page.goto(url);page.get_by_text('Connected · local authenticated session').wait_for();page.get_by_text('synthetic · connected').wait_for()
            send(3,'tools/call',{'name':write,'arguments':{'value':'synthetic denied'}})
            page.get_by_text('synthetic denied',exact=False).wait_for();page.get_by_role('button',name='Deny').click();assert result(3)['isError']
            send(4,'tools/call',{'name':write,'arguments':{'value':'synthetic approved'}})
            page.get_by_text('synthetic approved',exact=False).wait_for();page.get_by_role('button',name='Approve once').click();assert json.loads(result(4)['content'][0]['text'])['writes']==1
            page.get_by_text('No requests awaiting your decision.').wait_for();page.get_by_text('synthetic / write',exact=True).first.wait_for()
            page.get_by_role('button',name='Refresh discovery').click();page.get_by_text('Connected · local authenticated session').wait_for();assert not errors,errors
            if os.environ.get('ORIGEN_TEST_SCREENSHOT'):page.screenshot(path=os.environ['ORIGEN_TEST_SCREENSHOT'],full_page=True)
            page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');browser.close()
        print('PASS: Chromium dashboard discovery, real deny/approve actions, activity log, refresh, mobile overflow, and no page errors.')
    finally:
        proc.stdin.close()
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
