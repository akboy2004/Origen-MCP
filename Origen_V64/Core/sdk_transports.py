"""Reviewed local connector factories for MCP SDK v1.30+ (v1 only).
No untrusted URLs, headers, commands, environment variables or credentials accepted
from remote callers. Actual SDK integration must be verified on the target host.
"""
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path
from urllib.parse import urlsplit
import hashlib
import hmac
import os
import re


def _sdk_version():
    raw=version('mcp')
    # Restrict to the stable reviewed API family; do not guess at future SDK APIs.
    match=re.fullmatch(r'1\.(\d+)\.(\d+)',raw)
    if not match or int(match[1])<30:
        raise RuntimeError('Use a reviewed stable MCP SDK 1.30+ (1.x) environment; v2 integration pending')
    return raw


def origin(url):
    try:
        if not isinstance(url,str) or any(ord(c)<33 or ord(c)==127 for c in url) or '\\' in url:
            raise ValueError
        p=urlsplit(url)
        if p.scheme not in ('https','http') or not p.hostname or p.username is not None or p.password is not None or p.fragment:
            raise ValueError
        host=p.hostname.lower()
        if p.scheme=='http' and host not in ('127.0.0.1','::1'):
            raise ValueError
        port=p.port
        if port==0: raise ValueError
        return p.scheme,host,port if port is not None else (443 if p.scheme=='https' else 80)
    except (ValueError,TypeError):
        raise ValueError('Use an approved HTTPS URL or explicit loopback HTTP endpoint') from None


def guarded_http_factory(url):
    """For v1 SDK: don't trust proxies, redirects or alternate origins.
    Same-origin legacy SSE POST path is permitted. Use final canonical URL.
    A trusted local operator still needs DNS/network egress controls.
    """
    allowed=origin(url)
    def factory(headers=None,timeout=None,auth=None):
        import httpx
        async def check_request(request):
            if origin(str(request.url))!=allowed:
                raise RuntimeError('Cross-origin MCP request blocked')
        async def check_response(response):
            if 300<=response.status_code<400:
                raise RuntimeError('MCP redirect blocked; configure final approved URL')
        return httpx.AsyncClient(headers=headers,timeout=timeout or httpx.Timeout(30,read=300),
                                 auth=auth,follow_redirects=False,trust_env=False,verify=True,
                                 event_hooks={'request':[check_request],'response':[check_response]})
    return factory

@dataclass(frozen=True)
class HttpConnector:
    url: str = field(repr=False)
    transport: str = 'streamable-http'
    # Locally supplied credential/header provider, not inbound authorization headers.
    headers: tuple[tuple[str,str],...] = field(default=(),repr=False)
    def __post_init__(self):
        o=origin(self.url)
        if self.transport not in ('streamable-http','sse'): raise ValueError('Unknown transport')
        if not isinstance(self.headers,tuple): raise ValueError('Use immutable local headers')
        seen=set()
        for pair in self.headers:
            if not isinstance(pair,tuple) or len(pair)!=2: raise ValueError('Invalid header')
            k,v=pair
            if not isinstance(k,str) or not re.fullmatch(r'[!#$%&\'*+.^_`|~0-9A-Za-z-]+',k) or not isinstance(v,str) or any(ord(c)<32 or ord(c)==127 for c in v): raise ValueError('Invalid header')
            key=k.lower()
            if key in seen or key in ('host','origin','content-length','transfer-encoding','connection','mcp-session-id','mcp-protocol-version','proxy-authorization','cookie'):
                raise ValueError('Forbidden or duplicate header')
            seen.add(key)
        if self.headers and o[0]!='https': raise ValueError('Credentials require HTTPS')
    @asynccontextmanager
    async def __call__(self):
        _sdk_version()
        from mcp import ClientSession
        factory=guarded_http_factory(self.url)
        if self.transport=='streamable-http':
            from mcp.client.streamable_http import streamablehttp_client
            cm=streamablehttp_client(self.url,headers=dict(self.headers),httpx_client_factory=factory)
        else:
            from mcp.client.sse import sse_client
            cm=sse_client(self.url,headers=dict(self.headers),httpx_client_factory=factory)
        async with cm as streams:
            async with ClientSession(streams[0],streams[1]) as session:
                await session.initialize()
                yield session

@dataclass(frozen=True)
class StdioConnector:
    command: str = field(repr=False)
    args: tuple[str,...] = field(default=(),repr=False)
    cwd: str | None = field(default=None,repr=False)
    env: tuple[tuple[str,str],...] = field(default=(),repr=False)
    sha256: str | None = None
    def __post_init__(self):
        p=Path(self.command)
        if not p.is_absolute(): raise ValueError('Absolute locally reviewed executable required')
        if not isinstance(self.args,tuple) or any(not isinstance(a,str) or '\0' in a for a in self.args): raise ValueError('Invalid arguments')
        if self.cwd is not None and not Path(self.cwd).is_absolute(): raise ValueError('Absolute working directory required')
        if self.sha256 is not None and not re.fullmatch('[0-9a-fA-F]{64}',self.sha256): raise ValueError('Invalid executable digest')
        if not isinstance(self.env,tuple): raise ValueError('Use immutable environment')
        keys=set()
        for pair in self.env:
            if not isinstance(pair,tuple) or len(pair)!=2: raise ValueError('Invalid environment entry')
            k,v=pair
            if not isinstance(k,str) or not k or '=' in k or '\0' in k or not isinstance(v,str) or '\0' in v or k.upper() in keys: raise ValueError('Invalid environment entry')
            keys.add(k.upper())
    def executable(self):
        p=Path(self.command).resolve(strict=True)
        if not p.is_file() or (os.name=='nt' and p.suffix.lower()!='.exe'): raise ValueError('Reviewed executable required')
        if self.sha256:
            with p.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
            if not hmac.compare_digest(actual,self.sha256.lower()): raise ValueError('Executable integrity check failed')
        return str(p)
    @asynccontextmanager
    async def __call__(self):
        _sdk_version()
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        p=StdioServerParameters(command=self.executable(),args=list(self.args),cwd=self.cwd,env=dict(self.env))
        with open(os.devnull,'w',encoding='utf-8') as err:
            async with stdio_client(p,errlog=err) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    yield session
