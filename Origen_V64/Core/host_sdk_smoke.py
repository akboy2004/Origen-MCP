"""Opt-in, offline SDK acceptance probe using a bundled synthetic STDIO peer.
No gateway imports, credentials, network calls, package install or production changes.
Run with the existing gateway interpreter. Does not certify real server integration.
"""
from __future__ import annotations
import asyncio
import importlib.metadata as md
import json
import os
from pathlib import Path
import sys
from sdk_smoke_fixture import CONTENT, STRUCT, TEXT, URI, VERSION


def model_json(value):
    return value.model_dump(mode='json', by_alias=True, exclude_none=True)


async def check_session(session, uri_factory):
    checks = {}
    init = model_json(await session.initialize())
    checks['protocol_negotiation'] = init.get('protocolVersion') == VERSION
    checks['capabilities'] = all(k in init.get('capabilities', {}) for k in ('tools','resources','prompts'))
    listing = model_json(await session.list_tools())
    checks['tool_discovery'] = [x['name'] for x in listing['tools']] == ['fixture']
    out = model_json(await session.call_tool('fixture', arguments={}))
    checks['native_content_order_values'] = out.get('content') == CONTENT
    checks['native_structured_json'] = out.get('structuredContent') == STRUCT
    checks['native_error_flag'] = out.get('isError') is False
    listing = model_json(await session.list_resources())
    checks['resource_discovery'] = [x['uri'] for x in listing['resources']] == [URI]
    res = model_json(await session.read_resource(uri_factory(URI)))
    checks['resource_text'] = res['contents'][0]['text'] == TEXT
    prompts = model_json(await session.list_prompts())
    checks['prompt_discovery'] = [x['name'] for x in prompts['prompts']] == ['fixture']
    prompt = model_json(await session.get_prompt('fixture', arguments={}))
    checks['prompt_content'] = prompt['messages'] == [{'role':'user','content':{'type':'text','text':TEXT}}]
    return checks


def report(status, version=None, checks=None):
    return {'status':status, 'sdk_version':version, 'checks':checks or {}, 'public_release_approved':False, 'scope':'Synthetic local STDIO peer only; real gateway, OAuth, HTTP/SSE, ChatGPT and Windows isolation are not certified.'}


async def run():
    try: version = md.version('mcp')
    except md.PackageNotFoundError: return report('sdk_not_installed')
    # Reviewed v1 interfaces only; never modify an installed SDK to satisfy this probe.
    if not version.startswith('1.'): return report('sdk_family_not_reviewed', version)
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from pydantic import AnyUrl
        fixture = Path(__file__).with_name('sdk_smoke_fixture.py').resolve(strict=True)
        params = StdioServerParameters(command=sys.executable, args=['-I',str(fixture)], cwd=str(fixture.parent))
        with open(os.devnull, 'w', encoding='utf-8') as err:
            async with asyncio.timeout(30):
                async with stdio_client(params, errlog=err) as (reader,writer):
                    async with ClientSession(reader,writer) as session:
                        checks = await check_session(session,AnyUrl)
        return report('passed' if checks and all(checks.values()) else 'mismatch', version, checks)
    except Exception:
        # No exception details or environment paths in a shareable report.
        return report('probe_failed',version)


def main():
    result = asyncio.run(run())
    print(json.dumps(result, indent=2))
    return 0 if result['status']=='passed' else 2

if __name__ == '__main__': raise SystemExit(main())
