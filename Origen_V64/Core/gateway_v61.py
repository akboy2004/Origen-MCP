"""Optional owner bridge. Local operator controls are never registered as MCP tools."""
import asyncio
import hashlib
import json
import os
import secrets
import time
import logging
from pathlib import Path
from typing import Literal
from v52_check import check_files, pin

ROOT=Path(__file__).resolve().parent

_LOG = logging.getLogger("origen.owner")
_CREATES = frozenset(("origen_scene_request","origen_metahuman_request","chat64_origen_scene_request",
                      "chat64_origen_github_connect","chat64_origen_editor_request","chat64_origen_request_tool","chat64_origen_metahuman_request"))


def scope_for(owner):
    return hashlib.sha256(json.dumps(owner, separators=(',', ':')).encode()).hexdigest()


async def _run(payload, *, cleanup=False, authorize=None):
    msg = json.dumps(payload, allow_nan=False).encode()
    if len(msg) > 32768 or not await asyncio.to_thread(pin, 'NODE'):
        raise ValueError('Check request size and the reviewed Node environment.')
    env = {k: os.environ[k] for k in ('SystemRoot','WINDIR','LOCALAPPDATA','HOME',
                                     'USERPROFILE','TMP','TEMP','LANG') if k in os.environ}
    if authorize:
        authorize()
    flags = ['--withdraw'] if cleanup else []
    p = await asyncio.create_subprocess_exec(os.environ['ORIGEN_NODE_PATH'], str(ROOT/'owner61.mjs'),
        *flags, cwd=ROOT, env=env, stdin=-1, stdout=-1, stderr=-3)
    try:
        async with asyncio.timeout(30):
            p.stdin.write(msg)
            await p.stdin.drain()
            p.stdin.close()
            out = bytearray()
            while chunk := await p.stdout.read(8192):
                if len(out)+len(chunk)>65536:
                    raise ValueError("Owner response too large")
                out.extend(chunk)
            if await p.wait():
                raise ValueError("Owner or Studio session unavailable.")
            result = json.loads(out)
            if type(result) is not dict:
                raise ValueError("Unexpected owner response.")
            return result
    finally:
        if p.returncode is None:
            try:
                p.kill()
            except ProcessLookupError:
                pass
            await p.wait()


async def withdraw(owner, attempt=None):
    """Operator-only cleanup. Never exposed as a tool or selected by an RPC field."""
    return await _run(dict(scope=scope_for(owner), attempt=attempt), cleanup=True)


async def local_rpc(check, name, args):
    owner, expires = check()
    attempt = secrets.token_hex(32)
    dispatched = False
    def authorize():
        nonlocal dispatched
        if check() != (owner, expires):
            raise PermissionError("Owner approval changed")
        dispatched = True
    try:
        result = await _run(dict(scope=scope_for(owner), until=int(expires*1000),
            deadline=int(time.time()*1000)+30000, attempt=attempt, name=name, args=args),
            authorize=authorize)
        authorize()
        return result
    except (Exception, asyncio.CancelledError):
        # A lost child reply can follow a successful INSERT. Cancel exactly this
        # attempt without replaying it or consuming other clients' tickets.
        if dispatched and name in _CREATES:
            try:
                await withdraw(owner, attempt)
            except Exception:
                _LOG.warning("studio_cleanup_unconfirmed_pause_and_inspect")
        raise


def register(mcp,check):
    from mcp.types import ToolAnnotations
    read=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False)
    write=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=False)
    @mcp.tool(annotations=read)
    async def origen_studio_capabilities()->dict:
        """List Studio actions requiring local approval in STUDIO.cmd. No project access."""
        return await local_rpc(check,'origen_studio_capabilities',{})
    @mcp.tool(annotations=write)
    async def origen_scene_request(engine:Literal['unity','blender','unreal'],steps:list[dict])->dict:
        """Queue a reviewed scratch scene plan. Read origen_studio_capabilities first. Keep ticket private."""
        return await local_rpc(check,'origen_scene_request',dict(engine=engine,steps=steps))
    @mcp.tool(annotations=write)
    async def origen_metahuman_request(action:str,lod:int|None=None,name:str|None=None,
                                     weight_percent:int|None=None,limit_mm:int|None=None)->dict:
        """Request a locally reviewed character check or edit. No automatic data release."""
        return await local_rpc(check,'origen_metahuman_request',{k:v for k,v in
           dict(action=action,lod=lod,name=name,weight_percent=weight_percent,limit_mm=limit_mm).items() if v is not None})
    @mcp.tool(annotations=read)
    async def origen_studio_status(ticket:str)->dict:
        """Read the status of your Studio ticket."""
        return await local_rpc(check,'origen_studio_status',dict(ticket=ticket))
    @mcp.tool(annotations=write)
    async def origen_studio_collect(ticket:str)->dict:
        """Consume this client's reviewed Studio result at most once."""
        return await local_rpc(check,'origen_studio_collect',dict(ticket=ticket))
    @mcp.tool(annotations=write)
    async def origen_studio_cancel(ticket:str)->dict:
        """Withdraw an unclaimed plan or discard its result. Does not undo work."""
        return await local_rpc(check,'origen_studio_cancel',dict(ticket=ticket))

def main():
    from owner56 import evaluate
    from v52_check import report
    if not check_files() or not evaluate(report(),os.environ)['preflight_ok']:
        raise SystemExit('Owner setup incomplete. Run REMOTE_CHECK.cmd first.')
    from gateway_v52 import mcp,require_owner,serve
    if os.environ.get('ORIGEN_STUDIO_V61')=='reviewed':
        register(mcp,require_owner)
    serve()
if __name__=='__main__':main()

