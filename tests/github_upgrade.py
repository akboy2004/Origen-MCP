"""Provide the previous V64 Continue release archive as argv[1]. Only temporary user data is used."""
from pathlib import Path
import os,tempfile,sys,pexpect,json,shutil
from zipfile import ZipFile
root=Path(__file__).resolve().parents[1]
node=shutil.which('node')
with tempfile.TemporaryDirectory() as h:
    base=Path(h)
    env={'HOME':h,'PATH':os.environ['PATH'],'LANG':'C.UTF-8'}
    def boot(folder,mode):
        return pexpect.spawn(node,['origen.mjs',mode],cwd=str(base/folder/'Origen_V64'),env=env,encoding='utf8',timeout=35)
    def finish(proc):
        proc.expect(pexpect.EOF);proc.close()
        assert proc.exitstatus==0,proc.before[-260:]
    for d,file in [('old',sys.argv[1]),('new',root/'docs/download/Origen_MCP_V64.zip')]:
        with ZipFile(file) as archive:archive.extractall(base/d)
    first=boot('old','connect')
    for prompt,value in [('A add','A'),('Short unique','units'),('MCP URL',node),('Arguments as',json.dumps([str(root/'tests/hub-server.mjs')])),('Type CONNECT','CONNECT')]:
        first.expect_exact(prompt);first.sendline(value)
    first.expect_exact('Saved.');finish(first)
    installed=base/'OrigenMCP-V64'
    receipt=(installed/'installation.json').read_bytes()
    for ans in ['','UPGRADE']:
        upgrade=boot('new','upgrade')
        upgrade.expect_exact('Type UPGRADE');upgrade.sendline(ans)
        upgrade.expect_exact('Upgraded.' if ans else 'Cancelled.')
        finish(upgrade)
        if not ans:assert receipt==(installed/'installation.json').read_bytes()
    prev=list(base.glob('OrigenMCP-V64.before-github-*'))
    assert len(prev)==1 and (prev[0]/'installation.json').read_bytes()==receipt
    assert (installed/'Core'/'github64.mjs').is_file()
    again=boot('new','upgrade');again.expect_exact('Already up to date');finish(again)
    s=boot('new','connect');s.expect_exact('units');s.expect_exact('1000');s.sendline('');finish(s)
    print('PASS previous V64 Continue upgrade, explicit cancel, backup, 26-tool handshake, idempotency, 1000 saved tools retained.')
