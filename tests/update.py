"""Verify an opt-in release update in a disposable account."""
from pathlib import Path
import hashlib,tempfile,sys,os,subprocess
root=Path(__file__).resolve().parents[1]
app=root/'Origen_V64'
sys.path.insert(0,str(app/'Core'))
import update63
release=root/'docs/download/Origen_MCP_V64.zip'
actual=hashlib.sha256(release.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory() as d:
    dst=Path(d).resolve()
    for digest,v in [('0'*64,64),(actual,65)]:
        try:update63.stage(release,digest,dst,version=v)
        except ValueError:pass
        else:raise AssertionError('Unexpected update acceptance')
    assert not list(dst.iterdir())
    env=dict(PATH=os.environ['PATH'],HOME=d,CODEX_HOME=d+'/client')
    subprocess.run([sys.executable,'-B',str(app/'Core/update63.py'),str(release),'--sha256',actual,
        '--destination',str(dst),'--install'],check=True,cwd=dst,env=env,stdout=subprocess.DEVNULL,timeout=110)
    assert 'origen-v64' in (dst/'client/config.toml').read_text()
    assert (dst/'OrigenMCP-V64/Core/desktop64.mjs').read_bytes()==(app/'Core/desktop64.mjs').read_bytes()
    try:update63.stage(release,actual,dst)
    except ValueError:pass
    else:raise AssertionError('Unexpected overwrite')
    print('PASS pinned ZIP installation, version and hash checks, existing folder preserved.')
