"""Dedicated OAuth origin for one configured Cloudflare VPC Service. No Studio routes."""
import asyncio, os, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'Core'))
from owner56 import evaluate
from v52_check import check_files, report

async def serve():
    status=evaluate(report(),os.environ)
    missing=set(status['missing'])-{'node_config_hash_matches','uvx_hash_matches'}
    if missing or not check_files():
        raise SystemExit('Resolve owner preflight checks: '+', '.join(sorted(missing)))
    import uvicorn
    from model_server import app, mcp, require_owner, url
    from chat_https64 import register_chat
    from bridge_access import OriginGuard
    from owner56 import metadata
    from personal_host import URL, check_anonymous
    register_chat(mcp,require_owner)
    config=uvicorn.Config(OriginGuard(app.http_app(path='/mcp'),url), host='127.0.0.1',port=8767,
                          proxy_headers=False,access_log=False,log_level='warning')
    server=uvicorn.Server(config)
    task=asyncio.create_task(server.serve())
    try:
        while not server.started:
            if task.done():
                await task
                raise RuntimeError('Owner service stopped')
            await asyncio.sleep(0.05)
        access=await asyncio.to_thread(check_anonymous,URL,3)
        info=await asyncio.to_thread(metadata,url+'/mcp',url,URL)
        if not access['anonymous_denied'] or not info['metadata_gate_passed']:
            raise RuntimeError('Check the owner origin and OAuth metadata.')
        print('ORIGEN_READY_64',flush=True)
        await task
    finally:
        server.should_exit=True
        if not task.done():await task

if __name__=='__main__':
    asyncio.run(serve())
