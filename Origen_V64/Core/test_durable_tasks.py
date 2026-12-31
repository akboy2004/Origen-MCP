import asyncio, os, tempfile, time, unittest
from pathlib import Path
from durable_tasks import DurableTasks, TaskError
from gateway_security import GatewaySecurity, Grant, VerifiedAccess
from integrated_gateway import IntegratedGateway
from universal_router import ServerRoute, RouteDenied
from test_capability_router import RichFixture

class Jobs(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.dir=Path(self.temp.name); self.key=os.urandom(32)
        self.f=RichFixture(); self.review=True; self.expired=False; self.credential='first'; self.scope=frozenset({'work'})
        self.owner=('issuer','owner','client'); self.other=('issuer','other','client')
        grants=(Grant('a','discover'),Grant('a','connect'),Grant('a','call',all_keys=True,required_scopes=frozenset({'work'})))
        self.sec=GatewaySecurity('issuer','aud',{self.owner:grants,self.other:grants})
        self.g=IntegratedGateway(self.sec,[ServerRoute('a',self.f.connect,allow_all_tools=True)],{}, {},review_guard=lambda:self.review)
        self.j=DurableTasks(self.g,self.dir,self.key)
    async def asyncTearDown(self):
        await self.j.close(); await self.g.close(); self.temp.cleanup()
    async def verify(self): return VerifiedAccess(*self.owner,frozenset({'aud'}),self.scope,time.time()+100 if not self.expired else 0,self.credential)
    async def guest(self): return VerifiedAccess(*self.other,frozenset({'aud'}),frozenset({'work'}),time.time()+100,'other')
    async def submit(self): return await self.j.submit(self.verify,'a','look',{'query':'secret-argument'})
    async def wait(self,id):
        t=self.j.running.get(id)
        if t: await asyncio.wait_for(asyncio.gather(t,return_exceptions=True),3)
        await asyncio.sleep(0)
    async def test_native_and_reopen(self):
        self.f.result={'content':[{'type':'text','text':'नमस्ते private-result'},{'type':'image','data':'YWJj','mimeType':'image/png'},{'type':'image','data':'ZGVm','mimeType':'image/png'}],'structuredContent':{'x':[1,2]},'isError':False,'_meta':{'extra':True}}
        id=await self.submit(); await self.wait(id)
        self.assertEqual(await self.j.result(self.verify,id),self.f.result)
        data=(self.dir/(id+'.job')).read_bytes(); self.assertNotIn(b'private-result',data); self.assertNotIn(b'secret-argument',data)
        await self.j.close(); self.j=DurableTasks(self.g,self.dir,self.key)
        self.assertEqual(await self.j.result(self.verify,id),self.f.result); self.assertEqual(len(self.f.calls),1)
    async def test_wrong_owner(self):
        id=await self.submit(); await self.wait(id)
        for op in (self.j.status,self.j.result,self.j.cancel,self.j.remove):
            with self.assertRaises(RouteDenied): await op(self.guest,id)
    async def test_revocation(self):
        id=await self.submit(); await self.wait(id); self.sec.revoke_identity(self.owner)
        with self.assertRaises(RouteDenied): await self.j.result(self.verify,id)
    async def test_scope_reduction(self):
        id=await self.submit(); await self.wait(id); self.scope=frozenset()
        with self.assertRaises(RouteDenied): await self.j.result(self.verify,id)
    async def test_expired(self):
        self.expired=True
        with self.assertRaises(RouteDenied): await self.submit()
        self.assertEqual(self.f.opened,0)
    async def test_progress_and_cancel(self):
        started=asyncio.Event()
        async def call(name,arguments,progress_callback):
            await progress_callback(2,10,'private notification'); started.set(); await asyncio.Event().wait()
        self.f.call_tool=call
        id=await self.submit(); await asyncio.wait_for(started.wait(),3)
        self.assertEqual((await self.j.status(self.verify,id))['progress'],{'progress':2,'total':10})
        self.assertEqual((await self.j.cancel(self.verify,id))['state'],'cancelled_unknown')
        with self.assertRaises(TaskError): await self.j.result(self.verify,id)
    async def test_cancel_before_dispatch(self):
        id=await self.submit(); await self.j.cancel(self.verify,id)
        self.assertIn((await self.j.status(self.verify,id))['state'],{'cancelled_unknown','completed'})
        self.assertLessEqual(len(self.f.calls),1)
    async def test_crash_recovery_no_replay(self):
        # Create a valid interrupted record as a crash fixture; no task is spawned.
        id='1'*32; now=time.time(); self.j._write(dict(id=id,owner=self.j._owner(self.owner),server='a',tool='look',state='running',created=now,updated=now))
        await self.j.close(); self.j=DurableTasks(self.g,self.dir,self.key)
        self.assertEqual((await self.j.status(self.verify,id))['state'],'interrupted_unknown'); self.assertEqual(self.f.calls,[])
    async def test_error_no_replay(self):
        async def call(*args,**kwargs): self.f.calls.append('once'); raise RuntimeError('secret')
        self.f.call_tool=call; id=await self.submit(); await self.wait(id)
        self.assertEqual((await self.j.status(self.verify,id))['state'],'failed_unknown'); self.assertEqual(self.f.calls,['once'])
    async def test_capacity_and_remove(self):
        self.j.max_records=1; id=await self.submit(); await self.wait(id)
        with self.assertRaises(TaskError): await self.submit()
        await self.j.remove(self.verify,id)
        with self.assertRaises(RouteDenied): await self.j.status(self.verify,id)
    async def test_tamper_and_wrong_key(self):
        id=await self.submit(); await self.wait(id); p=self.dir/(id+'.job'); raw=p.read_bytes()
        p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaises(RouteDenied): await self.j.result(self.verify,id)
        p.write_bytes(raw); await self.j.close()
        with self.assertRaises(RouteDenied): DurableTasks(self.g,self.dir,os.urandom(32))
        self.j=DurableTasks(self.g,self.dir,self.key)
        self.assertEqual(await self.j.result(self.verify,id),self.f.result)
    async def test_duplicate_manager(self):
        with self.assertRaises(OSError): DurableTasks(self.g,self.dir,self.key)
    async def test_changed_review(self):
        id=await self.submit(); await self.wait(id); self.review=False
        with self.assertRaises(RouteDenied): await self.j.result(self.verify,id)
    async def test_invalid_id(self):
        with self.assertRaises(RouteDenied): await self.j.status(self.verify,'../outside')
    async def test_oversized_no_truncation(self):
        self.j.max_result=64; self.f.result={'content':[{'type':'text','text':'x'*200}]}
        id=await self.submit(); await self.wait(id); self.assertEqual((await self.j.status(self.verify,id))['state'],'failed_unknown')
        with self.assertRaises(TaskError): await self.j.result(self.verify,id)
    async def test_mutation_after_submit(self):
        # Authentication rotation after submit but before dispatch must not run tool.
        id=await self.submit(); self.credential='rotated'; await self.wait(id)
        self.assertEqual(self.f.calls,[]); self.assertEqual((await self.j.status(self.verify,id))['state'],'failed_unknown')
    async def test_list_scoped(self):
        id=await self.submit(); await self.wait(id)
        self.assertEqual([r['id'] for r in await self.j.list(self.verify)],[id]); self.assertEqual(await self.j.list(self.guest),[])
    async def test_actual_process_crash(self):
        import sys, subprocess
        await self.j.close()
        # The child really starts a long-running fixture operation and persists
        # its task before being killed. A fixed synthetic key is test-only.
        code='''
import asyncio,sys,time
from gateway_security import GatewaySecurity, Grant, VerifiedAccess
from integrated_gateway import IntegratedGateway
from universal_router import ServerRoute
from test_capability_router import RichFixture
from durable_tasks import DurableTasks
async def main():
    f=RichFixture(); ready=asyncio.Event()
    async def call(*a,**kw): ready.set(); await asyncio.Event().wait()
    f.call_tool=call
    owner=('issuer','owner','client')
    sec=GatewaySecurity('issuer','aud',{owner:(Grant('a','discover'),Grant('a','connect'),Grant('a','call',all_keys=True))})
    async def verify(): return VerifiedAccess(*owner,frozenset({'aud'}),frozenset({'work'}),time.time()+100,'first')
    g=IntegratedGateway(sec,[ServerRoute('a',f.connect,allow_all_tools=True)],{}, {})
    j=DurableTasks(g,sys.argv[1],b'x'*32)
    job=await j.submit(verify,'a','look'); await ready.wait(); print(job,flush=True); await asyncio.Event().wait()
asyncio.run(main())
'''
        child=subprocess.Popen([sys.executable,'-c',code,str(self.dir)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            id=(await asyncio.wait_for(asyncio.to_thread(child.stdout.readline),5)).strip(); self.assertRegex(id,r'^[0-9a-f]{32}$')
        finally:
            child.kill(); await asyncio.to_thread(child.communicate,timeout=5)
        self.j=DurableTasks(self.g,self.dir,b'x'*32)
        self.assertEqual((await self.j.status(self.verify,id))['state'],'interrupted_unknown'); self.assertEqual(self.f.calls,[])
    async def test_revoked_and_reenabled_before_run(self):
        id=await self.submit(); self.sec.revoke_identity(self.owner); self.sec.enable_identity(self.owner); await self.wait(id)
        self.assertEqual(self.f.calls,[]); self.assertEqual((await self.j.status(self.verify,id))['state'],'failed_unknown')
