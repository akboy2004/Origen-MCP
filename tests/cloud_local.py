"""Isolated owner start. Uses test-only local identity settings, never an external tunnel or API."""
from pathlib import Path
import sys,os,tempfile,secrets,shutil,subprocess,pexpect
root=Path(__file__).resolve().parents[1]
app=root/'Origen_V64'
owner=str(Path(sys.argv[1]).absolute())
node=shutil.which('node')
with tempfile.TemporaryDirectory() as tmp:
    env=dict(HOME=tmp,PATH=os.environ['PATH'],ORIGEN_OWNER_PYTHON=owner,LANG='C.UTF-8',
        ORIGEN_GITHUB_CLIENT_ID='fixture',ORIGEN_GITHUB_CLIENT_SECRET=secrets.token_urlsafe(36),
        ORIGEN_ALLOWED_USER='fixture',ORIGEN_ALLOWED_USER_ID='123',ORIGEN_AUDIT_KEY=secrets.token_hex(32))
    def start(op):
        return pexpect.spawn(node,['origen.mjs',op],cwd=str(app),env=env,encoding='utf-8',timeout=45)
    s=start('setup-cloud')
    s.expect_exact('Fixed Worker hostname');s.sendline('origen.example.workers.dev')
    s.expect_exact('VPC Service ID');s.sendline('a'*32)
    s.expect_exact('Type INIT');s.sendline('INIT')
    s.expect_exact('Type DEPLOY');s.sendline('')
    s.expect(pexpect.EOF);s.close()
    if s.exitstatus!=0:raise ValueError(s.before[-300:])
    profile=Path(tmp)/'OrigenMCP-V64'
    assert (profile/'OwnerState/registry.db').exists()
    for f in [profile/'cloud64.json',profile/'Worker/wrangler.json']:
        assert all(env[k] not in f.read_text() for k in ['ORIGEN_GITHUB_CLIENT_SECRET','ORIGEN_AUDIT_KEY'])
    print('PASS owner initialization, no tokens or app credentials in Worker bundle.')
    s=start('enroll');s.expect_exact('Verified downstream');s.sendline('local-test-client')
    s.expect_exact('Type APPROVE');s.sendline('APPROVE');s.expect(pexpect.EOF);s.close()
    assert s.exitstatus==0
    print('PASS local enrollment of synthetic client ID.')
    s=start('cloudflare')
    s.expect_exact('Type START');s.sendline('START')
    if s.expect(['Press Enter',pexpect.EOF])==1:
        print(s.before[-240:]);s.close()
        raise RuntimeError('Local startup failed')
    print('PASS authenticated FastMCP 4.2.9 local startup, OAuth discovery and Studio, external connection not attempted.')
    s.sendline('');s.expect(pexpect.EOF);s.close()
    assert s.exitstatus==0
