import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from bridge_access import Owner, OriginGuard, GuardedTools, identity
from managed_enrollment import EnrollmentRegistry
from persistent_audit import AuditJournal
from node_bridge import ROOT, node_call
from polyhaven_assets import API,CDN,download,verify,safe_gltf,plan,url_guard
from material_review import consume
from asset_tools import register


class Capture:
    def __init__(self):
        self.tools={}
    def tool(self,**options):
        def put(fn):
            if fn.__name__ in self.tools:raise AssertionError('duplicate')
            self.tools[fn.__name__]=fn
            return fn
        return put


class Bridge(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p=Path(d.name).resolve()
        self.enterContext(patch.dict(os.environ,ORIGEN_STATE_DIR=str(self.p),ORIGEN_POLYHAVEN='reviewed'))
        self.r=EnrollmentRegistry(self.p/'registry.db',create=True)
        self.addCleanup(self.r.close)
        self.a=AuditJournal(self.p/'audit.db',os.urandom(32),create=True)
        self.addCleanup(self.a.close)
        self.t=SimpleNamespace(claims={'login':'Owner','sub':'243'},expires_at=time.time()+800,client_id='fixture')
        self.owner=Owner(self.r,self.a,lambda:self.t,'owner','243')
        self.who=identity('243','fixture')
        self.r.register_pending(self.who,consent_ref='test-1',expires_at=time.time()+900)
        self.r.approve(self.who)
        self.payload=b'unit test content'
        self.item=dict(url='https://'+CDN+'/asset.png',size=len(self.payload),md5=hashlib.md5(self.payload).hexdigest())
        self.hits=0

    def fetch(self,url,host,limit,write,check):
        url_guard(url,host)
        check()
        if host==API:write(json.dumps({'diff':{'2k':{'png':self.item}}}).encode())
        else:
            self.assertEqual(host,CDN)
            self.hits+=1
            write(self.payload)

    def test_owner(self):
        self.assertEqual(self.owner.check()[0],self.who)
        for attr,value in [('client_id','other'),('claims',{'login':'other','sub':'243'}),
                           ('claims',{'login':'Owner','sub':'1'}),('expires_at',0),('expires_at',float('nan'))]:
            with patch.object(self.t,attr,value),self.assertRaises(PermissionError):
                self.owner.check()
        self.a.broken=True
        with self.assertRaises(PermissionError):self.owner.check()

    async def test_revoke_in_flight(self):
        @self.owner.wrap
        async def inflight():
            r=EnrollmentRegistry(self.p/'registry.db')
            try:r.revoke(self.who)
            finally:r.close()
            return 'private'
        with self.assertRaises(RuntimeError):await inflight()
        self.assertEqual(self.owner.active,0)
        with self.assertRaises(PermissionError):await inflight()
        self.assertEqual(self.a.verify()[0],3)

    async def test_origins(self):
        events=[]
        async def app(scope,receive,send):
            self.assertNotIn(b'x-forwarded-for',dict(scope['headers']))
            events.append(200)
        async def send(msg):
            if 'status' in msg:events.append(msg['status'])
        guard=OriginGuard(app,'https://fixture.invalid')
        host=(b'host',b'127.0.0.1:8767')
        for extra in [[],[(b'origin',b'https://chatgpt.com')],[(b'origin',b'null')],[host],
                      [(b'authorization',b'abc')]*2,[(b'origin',b'https://chatgpt.com')]*2]:
            await guard(dict(type='http',client=('127.0.0.1',5),headers=[host,(b'x-forwarded-for',b'x')]+extra),None,send)
        self.assertEqual(events,[200,200,403,403,403,403])

    @unittest.skipUnless(shutil.which('node'),'Node required')
    async def test_node(self):
        exe=Path(shutil.which('node')).resolve()
        cfg=self.p/'test.json'
        subprocess.run([exe,ROOT/'src'/'cli.mjs','init','--config',cfg],cwd=ROOT,capture_output=True,check=True,timeout=15)
        sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
        with patch.dict(os.environ,ORIGEN_NODE_PATH=str(exe),ORIGEN_NODE_CONFIG=str(cfg),
                        ORIGEN_NODE_SHA256=sha(exe),ORIGEN_NODE_CONFIG_SHA256=sha(cfg)):
            result=await node_call('origen_version',self.owner.check)
            self.assertEqual(json.loads(result.content[0].text)['version'],'0.34.0')
            cfg.write_bytes(b'{}')
            with self.assertRaises(PermissionError):await node_call('origen_version',self.owner.check)
            with self.assertRaises(PermissionError):await node_call('arbitrary',self.owner.check)

    async def test_material_queue(self):
        host=Capture()
        register(GuardedTools(host,self.owner),self.owner.check)
        fn=host.tools['origen_polyhaven_texture']
        with patch.dict(os.environ,ORIGEN_POLYHAVEN='off'),self.assertRaises(RuntimeError):
            await fn('fixture')
        with patch('polyhaven_assets.fetch',self.fetch):
            info=await fn('fixture',create_material=True)
            rid=info['material']['request_id']
            with self.assertRaises(PermissionError):consume(rid,'0'*64)
            pack,folder=consume(rid,info['sha256'])
            self.assertEqual(pack['asset'],'fixture')
            with self.assertRaises(PermissionError):consume(rid,info['sha256'])
            next_info=await fn('fixture',create_material=True)
            self.r.revoke(self.who)
            with self.assertRaises(PermissionError):consume(next_info['material']['request_id'],info['sha256'])

    def test_cache(self):
        def load():return download(self.p/'cache','test','texture','2k',self.owner.check)
        with patch('polyhaven_assets.fetch',self.fetch):
            one=load()
            self.assertFalse(one['cache_hit'])
            self.assertTrue(load()['cache_hit'])
            self.assertEqual(self.hits,1)
            folder=self.p/'cache'/one['pack']
            (folder/'diff.png').write_bytes(b'changed')
            with self.assertRaises(ValueError):verify(folder,one['sha256'])
            with self.assertRaises(ValueError):load()
            self.item['md5']='0'*32
            with self.assertRaises(ValueError):load()
            self.assertEqual(len(list((self.p/'cache').iterdir())),1)

    def test_rejects_external(self):
        for uri in ('../mesh.bin','https://example.invalid/x.bin','data:foo'):
            raw=json.dumps({'asset':{'version':'2.0'},'buffers':[{'uri':uri}]}).encode()
            with self.assertRaises(ValueError):safe_gltf(raw,{'mesh.bin'})
        with self.assertRaises(ValueError):url_guard('https://example.invalid/',CDN)
        with self.assertRaises(ValueError):download(self.p,'test','texture','16k',self.owner.check)
        with self.assertRaises(ValueError):plan({'gltf':{'2k':{'gltf':dict(self.item,include={'NUL.bin':self.item})}}},'model','2k')

    async def test_gateway_registration(self):
        import importlib,sys
        app=Capture()
        binding=SimpleNamespace(mcp=GuardedTools(app,self.owner),app=app,require_owner=self.owner.check,
                                BLENDER_LOCK=asyncio.Lock(),url='https://fixture.invalid')
        with patch.dict(sys.modules,{'model_server':binding,'fastmcp.tools':SimpleNamespace(ToolResult=object)}):
            for name in ('professional_server','gateway_v51'):sys.modules.pop(name,None)
            importlib.import_module('gateway_v51')
            names=set(app.tools)
            self.assertEqual(len(names),17)
            self.assertNotIn('origen_blender_model',names)
            self.assertIn('origen_unity_live_check',names)
            self.assertTrue((await app.tools['origen_auth_check']())['authorized'])
            self.r.revoke(self.who)
            for fn in app.tools.values():
                with self.assertRaises(PermissionError):await fn()

    @unittest.skipIf(os.name=='nt','POSIX permission check')
    def test_private_state(self):
        from private_state import ensure_private
        p=self.p/'state'
        p.mkdir(mode=0o700)
        self.assertEqual(ensure_private(p),p)
        p.chmod(0o750)
        with self.assertRaises(PermissionError):ensure_private(p)
