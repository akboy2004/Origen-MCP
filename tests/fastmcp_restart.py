"""Two real FastMCP instances, isolated test registration, no identity-provider login."""
import os, sys, subprocess, tempfile
from pathlib import Path

fixture = r"""
import asyncio, socket
from unittest.mock import patch
from fastmcp import settings
from fastmcp.server.auth.providers.github import GitHubProvider
from mcp.shared.auth import OAuthClientInformationFull
from owner_grant62 import provider_for
import os,sys
from pathlib import Path
async def test():
    assert settings.home.resolve() == Path(os.environ['FASTMCP_HOME']).resolve()
    url = 'https://origen-fixture.invalid'
    redirect = 'https://chatgpt.com/connector_platform_oauth_redirect'
    provider = provider_for(GitHubProvider,url)(client_id='local-fixture',
        client_secret='isolated-example-test-only-do-not-use-for-accounts',
        base_url=url,required_scopes=['read:user'],allowed_client_redirect_uris=[redirect])
    if sys.argv[1]=='register':
        await provider.register_client(OAuthClientInformationFull(
            client_id='test-registration',redirect_uris=[redirect]))
    client = await provider.get_client('test-registration')
    assert client and client.client_id=='test-registration' and str(client.redirect_uris[0])==redirect
with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')):
    asyncio.run(test())
"""
with tempfile.TemporaryDirectory() as directory:
    env={k:v for k,v in os.environ.items() if k in ('PATH','SystemRoot','WINDIR','LANG')}
    env.update(HOME=directory,LOCALAPPDATA=directory,USERPROFILE=directory,FASTMCP_HOME=directory)
    for op in ['register','reload']:
        subprocess.run([sys.executable,'-B','-c',fixture,op],cwd=Path(__file__).resolve().parents[1]/'Origen_V64/Core',env=env,check=True,timeout=35)
    print("PASS FastMCP registration restored after fresh process. No GitHub or ChatGPT login tested.")
