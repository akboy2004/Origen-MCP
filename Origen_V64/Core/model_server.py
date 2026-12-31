"""Compatibility binding for V50 inspection tools. No generic Blender Python tool."""
import asyncio
import os
from dependency60 import require_owner_runtime
require_owner_runtime()
from fastmcp import FastMCP
from fastmcp.server.auth.providers.github import GitHubProvider
from fastmcp.server.dependencies import get_access_token
from bridge_access import Owner, GuardedTools, root, key, public_host
from persistent_audit import AuditJournal
from owner_grant62 import provider_for
from managed_enrollment import EnrollmentRegistry

url=os.environ["ORIGEN_PUBLIC_URL"]
public_host(url)
base=root()
owner=Owner(EnrollmentRegistry(base/'registry.db'),AuditJournal(base/'audit.db',key()),
            get_access_token,os.environ["ORIGEN_ALLOWED_USER"],os.environ["ORIGEN_ALLOWED_USER_ID"])
auth=provider_for(GitHubProvider,url)(client_id=os.environ['ORIGEN_GITHUB_CLIENT_ID'],
    client_secret=os.environ['ORIGEN_GITHUB_CLIENT_SECRET'],base_url=url,required_scopes=['read:user'],
    allowed_client_redirect_uris=['https://chatgpt.com/connector_platform_oauth_redirect','https://chatgpt.com/connector/oauth/*'])
app=FastMCP("Origen MCP V64",auth=auth,mask_error_details=True)
mcp=GuardedTools(app,owner)
require_owner=owner.check
BLENDER_LOCK=asyncio.Lock()
