"""V64 local owner regression. No sign-in, external connection or administrator account."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from bridge_access import Owner, identity
import gateway_v61 as gateway
from managed_enrollment import EnrollmentRegistry
from owner_grant62 import provider_for
from persistent_audit import AuditJournal


class Grant(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        class Provider:
            async def verify_token(inner,token):
                return self.upstream
        self.provider=provider_for(Provider,"https://fixture.invalid")()
        self.payload=dict(iss="https://fixture.invalid/",aud="https://fixture.invalid/mcp",
                          client_id="client",jti="fixture",scope="read:user",exp=int(time.time()+600))
        self.provider.jwt_issuer=SimpleNamespace(verify_token=lambda token,expected_token_use:self.payload)
        self.upstream=SimpleNamespace(subject="123",client_id="123",scopes=["read:user"],expires_at=None,
            claims={"sub":"123","login":"fixture","private":"hidden"},model_copy=lambda update:SimpleNamespace(**update))

    async def test_verified_proxy_binding_does_not_mutate_cached_user(self):
        bound=await self.provider.verify_token("fixture")
        self.assertEqual(bound.client_id,"client")
        self.assertEqual(self.upstream.client_id,"123")
        self.assertEqual(bound.expires_at,self.payload["exp"])
        self.assertEqual(set(bound.claims),{"login","sub"})
        self.assertNotIn("mfa",bound.claims)
        self.upstream.expires_at=int(time.time()+60)
        self.assertEqual((await self.provider.verify_token("fixture")).expires_at,self.upstream.expires_at)

    async def test_exact_grant(self):
        for key,value in (("iss","https://other.invalid/"),("aud","https://fixture.invalid/"),
                ("scope","read:user other"),("scope",""),("scope","read:user\tother"),
                ("client_id",""),("exp",0),("exp",True),("jti","")):
            with self.subTest(key=key),patch.dict(self.payload,{key:value}),self.assertLogs("origen.owner") as log:
                self.assertIsNone(await self.provider.verify_token("fixture"))
                self.assertFalse(any("fixture" in msg for msg in log.output))

    async def test_missing_upstream_denied(self):
        self.upstream=None
        self.assertIsNone(await self.provider.verify_token("fixture"))


@unittest.skipUnless(shutil.which("node"),"Node 24 required")
class Queue(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        root=Path(tmp).resolve()
        self.site=root/"OrigenMCP-V64"
        self.site.mkdir(mode=0o700)
        self.queue=self.site/"Queue"
        self.queue.mkdir(mode=0o700)
        self.node=Path(shutil.which("node")).resolve()
        with self.node.open("rb") as f:
            digest=hashlib.file_digest(f,"sha256").hexdigest()
        self.enterContext(patch.dict(os.environ,HOME=str(root),LOCALAPPDATA=str(root),USERPROFILE=str(root),
            ORIGEN_NODE_PATH=str(self.node),ORIGEN_NODE_SHA256=digest,ORIGEN_STATE_DIR=str(root),
            ORIGEN_ALLOWED_USER_ID="123"))
        self.admin("")
        self.enroll=EnrollmentRegistry(root/"registry.db",create=True)
        self.addCleanup(self.enroll.close)
        self.audit=AuditJournal(root/"audit.db",os.urandom(32),create=True)
        self.addCleanup(self.audit.close)
        self.who=identity("123","client")
        self.expires=time.time()+60
        self.enroll.register_pending(self.who,consent_ref="synthetic",expires_at=self.expires)
        self.enroll.approve(self.who)
        self.token=SimpleNamespace(claims=dict(login="fixture",sub="123"),expires_at=time.time()+900,client_id="client")
        self.check=Owner(self.enroll,self.audit,lambda:self.token,"fixture","123").check

    def admin(self,op):
        code="""import {Studio} from './studio61.mjs';
            const q=new Studio(process.argv[1],{create:process.argv[2]==='create'});
            """+op+";q.close()"
        subprocess.run([self.node,"--input-type=module","-e",code,str(self.queue),"open" if op else "create"],
            cwd=gateway.ROOT,check=True,timeout=30,capture_output=True)

    def state(self):
        db=sqlite3.connect(self.queue/"previews.sqlite")
        try:
            return dict(db.execute("SELECT id,state FROM studio61").fetchall())
        finally:
            db.close()

    def submit(self,check=None):
        return gateway.local_rpc(check or self.check,"origen_scene_request",
                  dict(engine="unity",steps=[dict(op="box",id="Example")]))

    async def test_shorter_enrollment_expiry_and_cross_client(self):
        plan=await self.submit()
        self.assertEqual(plan["expires"],int(self.expires*1000))
        other=lambda:(identity("123","other"),self.expires)
        with self.assertRaises(ValueError):
            await gateway.local_rpc(other,"origen_studio_status",dict(ticket=plan["ticket"]))

    async def test_terminal_revoke_pending_running_and_other_client(self):
        job=await self.submit()
        self.admin("const [r]=q.overview();q.decide({op:'approve',pin:r.pin,id:r.id});q.claim('unity',r.id)")
        pending=await self.submit()
        other=await self.submit(lambda:(identity("123","other"),self.expires))
        out=await asyncio.to_thread(subprocess.check_output,
            [sys.executable,"-B",str(gateway.ROOT/"bridge_access.py"),"revoke","--client","client"],timeout=40)
        self.assertEqual(json.loads(out)["studio"],dict(verified=True,cancelled=1,uncertain=1))
        self.assertEqual(self.state(),{job["id"]:"uncertain",pending["id"]:"cancelled",other["id"]:"pending"})
        self.assertFalse(self.enroll.allowed(self.who))
        with self.assertRaises(PermissionError):
            await self.submit()
        with self.assertRaises(ValueError):
            await self.submit(lambda:(self.who,self.expires))  # preauthorized in-flight request

    async def test_missing_helper_does_not_prevent_revocation(self):
        with patch.dict(os.environ,ORIGEN_NODE_SHA256="0"*64):
            result=await asyncio.to_thread(subprocess.run,
                [sys.executable,"-B",str(gateway.ROOT/"bridge_access.py"),"revoke","--client","client"],
                timeout=30,capture_output=True)
        self.assertEqual(result.returncode,2)
        self.assertFalse(json.loads(result.stdout)["studio"]["verified"])
        self.assertFalse(self.enroll.allowed(self.who))

    async def test_cancelled_await_and_lost_reply_cleanup(self):
        first=await self.submit()
        run=gateway._run
        for exc in (asyncio.CancelledError(),TimeoutError("lost reply")):
            async def interrupt(*a,**kw):
                value=await run(*a,**kw)
                if kw.get("cleanup"):return value
                raise exc
            with patch.object(gateway,"_run",interrupt),self.assertRaises(type(exc)):
                await self.submit()
            self.assertEqual(self.state()[first["id"]],"pending")
        self.assertCountEqual(list(self.state().values()),["pending","cancelled","cancelled"])

    async def test_postcheck_revocation(self):
        count=0
        def during():
            nonlocal count
            count+=1
            if count==3:
                self.enroll.revoke(self.who)
            return self.check()
        with self.assertRaises(PermissionError):
            await self.submit(during)
        self.assertEqual(list(self.state().values()),["cancelled"])

    async def test_denied_rpc_cannot_withdraw_scope(self):
        job=await self.submit()
        with self.assertRaises(ValueError):
            await gateway.local_rpc(self.check,"--withdraw",{})
        self.assertEqual(self.state()[job["id"]],"pending")


if __name__=="__main__":
    unittest.main()
