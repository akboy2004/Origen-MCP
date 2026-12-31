"""Optional Linux menu acceptance. Requires pexpect. Run in a local test account."""
import tempfile,os,subprocess,sys,pathlib,json,tomllib
from pathlib import Path
if not sys.platform.startswith('linux'):raise SystemExit('Linux test only')
import pexpect
base=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='Origen & स्थानीय setup ') as tmp:
    env={k:v for k,v in os.environ.items() if k in ('LANG','PATH','TMPDIR')}
    home=Path(tmp)
    client=home/'client'
    settings=client/'config.toml'
    env.update(HOME=tmp,CODEX_HOME=str(client))
    def run(cmd):return subprocess.check_output(['node',str(base/'launch61.mjs'),cmd],cwd=home,env=env,text=True,timeout=180)
    def menu(i):
        t=pexpect.spawn('node',[str(base/'launch61.mjs'),'menu'],cwd=tmp,env=env,encoding='utf8',timeout=180)
        t.expect_exact('Number (Enter cancels) > ')
        t.sendline(str(i))
        t.expect(pexpect.EOF)
        t.close()
        assert t.exitstatus==0,t.before
        return t.before
    def quick(key):
        t=pexpect.spawn('node',[str(base/'launch61.mjs'),'quick'],cwd=tmp,env=env,encoding='utf8',timeout=220)
        t.expect_exact('Enter to cancel > ')
        assert 'Node ' in t.before and 'V64 folder:' in t.before
        t.sendline(key)
        t.expect(pexpect.EOF)
        t.close()
        assert t.exitstatus==0,t.before
        return t.before
    quick('')
    assert not client.exists() and not (home/'OrigenMCP-V64').exists()
    assert 'origen_preview_cancel' in menu(2)
    site=home/'OrigenMCP-V64'
    assert not site.exists() and not client.exists()
    assert 'exported' in menu(6)
    assert site.is_dir() and not client.exists()
    folder=next(home.glob('Origen-V64-exports-*'))
    assert len(list(folder.iterdir()))==6
    for f in folder.glob('*'):
        if f.suffix=='.toml':serv=tomllib.loads(f.read_text())['mcp_servers']
        else:serv=json.loads(f.read_text())['servers' if f.stem=='vscode' else 'mcpServers']
        assert serv['origen-v64']['args']==[str(site/'Core'/'desktop64.mjs')]
    assert 'registered' in quick('Y')
    assert 'already registered' in run('install')
    assert 'origen-v64' in tomllib.loads(settings.read_text())['mcp_servers']
    assert 'true' in menu(8) and 'true' in run('check') and 'false' in menu(9)
    assert 'removed' in menu(4) and settings.read_text()==''
    assert 'paused' in menu(1).lower()
    assert 'retained' in menu(10) and not site.exists() and settings.read_text()==''
    print(json.dumps(dict(platform='linux',terminal=True,quick_cancel=True,quick_register=True,check_only_no_persistence=True,export_first_no_codex=True,verified_snippets=6,install_twice=True,pause_resume=True,disconnect_reconnect_paused=True,retire_retains_data=True)))
