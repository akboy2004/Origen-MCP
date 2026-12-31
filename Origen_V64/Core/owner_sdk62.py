"""Offline FastMCP acceptance with synthetic grants, private state and in-process ASGI.
Run separately in the locked owner environment. No public socket, browser or login.
"""
import asyncio
import json
import logging
import hashlib
import shutil
import subprocess
import os
from pathlib import Path
import secrets
import socket
import tempfile
import time
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock


import sys
CHAT = '--chatgpt' in sys.argv

def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def local_studio(root, *, release=False):
    folder = root/"OrigenMCP-V64"/"Queue"
    if not release:
        folder.parent.mkdir(mode=0o700)
        folder.mkdir(mode=0o700)
    code = """
    import {Studio} from './studio61.mjs';
    const q=new Studio(process.argv[1],{create:process.argv[2]==='create'});
    if(process.argv[3]==='chat'&&process.argv[2]==='create'){
        const {ChatAccess}=await import('./chat64.mjs');
        new ChatAccess(q).change({mode:'https'});
    }
    if(process.argv[2]==='release'){
        const [job]=q.overview().filter(item=>item.state==='pending'&&item.engine==='unity');
        q.decide({id:job.id,pin:job.pin,op:'approve'});
        const claim=q.claim('unity',job.id);
        const reviewed=q.complete(claim,{status:'applied',created:1});
        q.decide({id:job.id,pin:reviewed.resultPin,op:'release'});
    }
    q.close();
    """
    node=Path(shutil.which("node")).resolve(strict=True)
    with node.open("rb") as fh:
        os.environ["ORIGEN_NODE_SHA256"]=hashlib.file_digest(fh,"sha256").hexdigest()
    os.environ["ORIGEN_NODE_PATH"]=str(node)
    if not release:
        cfg=root/"fixture.json"
        gateway=Path(__file__).resolve().parent/"origen-mcp"
        subprocess.run([node,gateway/"src"/"cli.mjs","init","--config",cfg],cwd=gateway,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=30)
        os.environ["ORIGEN_NODE_CONFIG"]=str(cfg)
        os.environ["ORIGEN_NODE_CONFIG_SHA256"]=hashlib.sha256(cfg.read_bytes()).hexdigest()
    subprocess.run([node,"--input-type=module","-e",code,str(folder),"release" if release else "create","chat" if CHAT else "owner"],
        cwd=Path(__file__).resolve().parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=30)


async def exercise(root):
    from managed_enrollment import EnrollmentRegistry
    from persistent_audit import AuditJournal
    from bridge_access import identity, OriginGuard
    from oauth_metadata_check import validate_metadata
    from gateway_v61 import register
    from security_core import discover_tools
    from fastmcp.server.auth.oauth_proxy.models import ClientCode
    from fastmcp.server.auth.oauth_proxy import proxy
    from fastmcp.server.auth.auth import TokenVerificationError
    import httpx
    import httpx2
    from mcp.shared.auth import OAuthClientInformationFull

    origin = os.environ["ORIGEN_PUBLIC_URL"]
    client = OAuthClientInformationFull(client_id="fixture-app",
        redirect_uris=["https://chatgpt.com/connector_platform_oauth_redirect"])
    who = identity("123",client.client_id)
    registry = EnrollmentRegistry(root/"registry.db",create=True)
    registry.register_pending(who,consent_ref="fixture",expires_at=time.time()+600)
    registry.approve(who)
    registry.close()
    AuditJournal(root/"audit.db",bytes.fromhex(os.environ["ORIGEN_AUDIT_KEY"]),create=True).close()
    local_studio(root)
    if CHAT:
        from model_server import mcp,require_owner
        from chat_https64 import register_chat as register
    else:
        from gateway_v52 import mcp,require_owner
    from model_server import app, auth, owner
    register(mcp,require_owner)
    api = app.http_app(path="/mcp")
    tools = {item.name for item in await app.list_tools()}
    require(len(tools)==(12 if CHAT else 27) and "origen_studio_cancel" in tools,"Registration failed")
    report = {"registered": len(tools)}
    class Catalog:
        async def list_tools(self, *, params=None):
            n=int(params.cursor) if params else 1
            return SimpleNamespace(tools=[SimpleNamespace(name=f"tool{n}")],next_cursor="2" if n==1 else None)
    require(set(await discover_tools(Catalog()))=={"tool1","tool2"},"SDK pagination failed")
    report["sdk_pagination"]=True
    scopes=["read:user"]
    # Seed the provider boundary after its external handshake. No provider call.
    code = ClientCode(code=secrets.token_urlsafe(),client_id=client.client_id,
        redirect_uri=str(client.redirect_uris[0]),code_challenge=secrets.token_urlsafe(32),
        code_challenge_method="S256",scopes=scopes,created_at=time.time(),expires_at=time.time()+120,
        idp_tokens=dict(access_token=secrets.token_urlsafe(),refresh_token=secrets.token_urlsafe(),
                        scope="read:user",expires_in=900))
    await auth._code_store.put(key=code.code,value=code,ttl=120)
    pair = await auth.exchange_authorization_code(client,code)

    mode="ok"
    def github(request):
        if mode=="outage":
            return httpx2.Response(503)
        if request.url.path=="/user":
            return httpx2.Response(200,json={"id":123,"login":"fixture"})
        require(request.url.path=="/user/repos","Unexpected provider path")
        return httpx2.Response(200,headers={"x-oauth-scopes":"read:user" if mode=="ok" else "other"})
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(github)) as fake:
        auth._token_validator._http_client = fake
        legacy=await auth.load_access_token(pair.access_token)
        require(legacy.client_id=="123" and legacy.expires_at is None,"Provider contract changed")
        report["legacy_identity_mismatch"]=True
        verified=await auth.verify_token(pair.access_token)
        require(verified.client_id==client.client_id and verified.expires_at>time.time(),"Grant binding failed")
        report["grant_binding"]=True
        mode="outage"
        try:
            await auth.verify_token(pair.access_token)
        except TokenVerificationError:
            report["outage_denied"]=True
        else:
            raise RuntimeError("Outage incorrectly accepted")
        mode="no-scope"
        require(await auth.verify_token(pair.access_token) is None,"Missing scope accepted")
        mode="ok"
        report["scope_and_recovery"]=await auth.verify_token(pair.access_token) is not None
        require(report["scope_and_recovery"],"Recovery failed")
        transport=httpx.ASGITransport(app=OriginGuard(api,origin),client=("127.0.0.1",12345))
        async with api.router.lifespan_context(api), httpx.AsyncClient(transport=transport,base_url=origin) as local:
            prm=(await local.get("/.well-known/oauth-protected-resource/mcp")).json()
            asm=(await local.get("/.well-known/oauth-authorization-server")).json()
            require(validate_metadata(prm,asm,origin+"/mcp",origin+"/")["metadata_gate_passed"],"Discovery failed")
            report["issuer_audience_s256"]=True
            headers={"accept":"application/json, text/event-stream"}
            async def rpc(n,method,params):
                return await local.post("/mcp",headers=headers,json=dict(jsonrpc="2.0",id=n,method=method,params=params))
            init=dict(protocolVersion="2025-11-25",capabilities={},clientInfo=dict(name="fixture",version="1"))
            require((await rpc(1,"initialize",init)).status_code==401,"Anonymous access accepted")
            headers["authorization"]="Bearer "+pair.access_token
            response=await rpc(2,"initialize",init)
            require(response.status_code==200,"Authenticated initialization failed")
            if "mcp-session-id" in response.headers:
                headers["mcp-session-id"]=response.headers["mcp-session-id"]
            headers["mcp-protocol-version"]="2025-11-25"
            await local.post("/mcp",headers=headers,json=dict(jsonrpc="2.0",method="notifications/initialized"))
            response=await rpc(3,"tools/call",dict(name=("origen_ping" if CHAT else "origen_auth_check"),arguments={}))
            require(response.status_code==200 and ((CHAT and "connected" in response.text) or (not CHAT and '"authorized"' in response.text and '"V64"' in response.text)),
                    "Owner tool response missing")
            if not CHAT: require("mfa_verified" in response.text and "null" in response.text,"Unexpected MFA claim")
            report["asgi_owner_call"]=True
            async def call(n,name,args,*,denied=False):
                reply=await rpc(n,"tools/call",dict(name=name,arguments=args))
                require(reply.status_code==200,"Fixture RPC transport error")
                payload=reply.text
                if "text/event-stream" in reply.headers["content-type"]:
                    payload=next(s[5:].strip() for s in payload.splitlines() if s.startswith("data:"))
                result=json.loads(payload)["result"]
                require(bool(result.get("isError"))==denied,"Unexpected fixture RPC state: "+name)
                if not denied:
                    return result["structuredContent"]
            ping=await call(20,"origen_ping",{})
            require(ping["status"]=="connected","Bundled gateway failed to respond")
            if not CHAT:
                require((await call(21,"origen_version",{}))["security_build"]=="V64","Bridge mismatch")
                require("servers" in await call(22,"origen_status",{}),"Missing status")
                report["node_diagnostics"]=3
            else:
                require(ping["enabled"] and ping["mode"]=="https","ChatGPT profile disabled")
                await call(21,"origen_scene_request",dict(engine="unknown",steps=[dict(id="Denied",op="box")]),denied=True)
                report["unknown_editor_blocked"]=True
            caps=await call(5,"origen_studio_capabilities",{})
            require(caps["version"]==64,"Wrong queue version")
            plan=await call(6,"origen_scene_request",dict(engine="unity",steps=[dict(id="Fixture",op="box")]))
            key=dict(ticket=plan["ticket"])
            require((await call(7,"origen_studio_status",key))["state"]=="pending","No pending plan")
            local_studio(root,release=True)
            require((await call(8,"origen_studio_collect",key))["state"]=="collected","Review failed")
            await call(9,"origen_studio_collect",key,denied=True)
            task=await call(10,"origen_metahuman_request",dict(action="rig_report"))
            require((await call(11,"origen_studio_cancel",dict(ticket=task["ticket"])))["state"]=="cancelled","Cancel failed")
            report["studio_fixture_calls"]=6
            report["collection_replay_denied"]=True
            owner.registry.revoke(who)
            denied=await rpc(12,"tools/call",dict(name=("origen_ping" if CHAT else "origen_auth_check"),arguments={}))
            require('"authorized"' not in denied.text and ('isError' in denied.text or '"error"' in denied.text),
                    "Revoked client allowed")
            report["revocation_in_session"]=True
        refresh=await auth.load_refresh_token(client,pair.refresh_token)
        require(refresh is not None,"Missing fixture refresh grant")
        exchange=AsyncMock(return_value=dict(access_token=secrets.token_urlsafe(),
                       refresh_token=secrets.token_urlsafe(),scope="read:user",expires_in=900))
        with patch.object(auth, "_upstream_oauth_client",return_value=nullcontext(SimpleNamespace(refresh_token=exchange))):
            rotated=await auth.exchange_refresh_token(client,refresh,scopes)
        require(rotated.refresh_token!=pair.refresh_token and await auth.verify_token(rotated.access_token),
                "Rotation failed")
        require(await auth.load_refresh_token(client,pair.refresh_token) is None,"Repeated refresh allowed")
        require(await auth.verify_token(rotated.access_token),"Unexpected grant end during duplicate grace")
        report["immediate_duplicate_rejected_grant_retained"]=True
        # FastMCP 4.2.9 distinguishes a lost-reply retry from later reuse.
        clock=SimpleNamespace(time=lambda: time.time()+proxy._REFRESH_REUSE_GRACE_SECONDS+1)
        with patch.object(proxy,"time",clock),patch.object(auth,"_revoke_upstream",new=AsyncMock()) as revoke:
            require(await auth.load_refresh_token(client,pair.refresh_token) is None,"Replay accepted")
            revoke.assert_awaited_once()
        require(await auth.verify_token(rotated.access_token) is None,"Late reuse did not end grant")
        report["refresh_rotation_reuse_denied"]=True
    owner.registry.close()
    owner.audit.close()
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    logging.disable(logging.CRITICAL)  # Never print fixture token references or temporary paths.
    with tempfile.TemporaryDirectory() as tmp:
        env={k:v for k,v in os.environ.items() if k in ("PATH","SystemRoot","WINDIR","LANG")}
        env.update(HOME=tmp,USERPROFILE=tmp,LOCALAPPDATA=tmp,FAST_MCP_HOME=tmp,
            ORIGEN_STATE_DIR=tmp,ORIGEN_PUBLIC_URL="https://fixture.invalid",
            ORIGEN_AUDIT_KEY=secrets.token_hex(32),ORIGEN_ALLOWED_USER_ID="123",
            ORIGEN_ALLOWED_USER="fixture",ORIGEN_GITHUB_CLIENT_ID="fixture",
            ORIGEN_GITHUB_CLIENT_SECRET=secrets.token_urlsafe(36),ORIGEN_STUDIO="reviewed")
        with patch.dict(os.environ,env,clear=True),patch.object(socket.socket,"connect",side_effect=AssertionError("Network disabled")):
            asyncio.run(exercise(Path(tmp).resolve()))
