import asyncio, base64, io, json, os, socket, sys, time, unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode, parse_qs, urlsplit
from PIL import Image, PngImagePlugin
import test_v51_bridge as bridge
import test_v51_wire as wire
from bridge_access import identity, GuardedTools
from provider_callback import authorize
from reviewed_view import _page
from studio import propose,remote,operator,local_list,sha
from studio_visual import prepare,compare,clean,pack,adjust
from studio_tools import register

class Studio(unittest.IsolatedAsyncioTestCase):
    setUp=bridge.Bridge.setUp
    async def test_studio_profile(self):
        import importlib
        for mode,count in [('off',17),('reviewed',21)]:
            app=bridge.Capture()
            binding=SimpleNamespace(mcp=GuardedTools(app,self.owner),app=app,require_owner=self.owner.check,
                                    BLENDER_LOCK=asyncio.Lock(),url='https://fixture.invalid')
            with patch.dict(sys.modules,{'model_server':binding,'fastmcp.tools':SimpleNamespace(ToolResult=SimpleNamespace)}), patch.dict(os.environ,ORIGEN_STUDIO=mode):
                for name in ('professional_server','gateway_v51','gateway_v52'):
                    sys.modules.pop(name,None)
                importlib.import_module('gateway_v52')
                self.assertEqual(len(app.tools),count)
                if mode=='reviewed':
                    q=await app.tools['origen_preview_request']('blender','cube','abcdef',500)
                    self.assertEqual(q['state'],'pending')
                    self.r.revoke(self.who)
                    with self.assertRaises(PermissionError):await app.tools['origen_preview_history']()
                else:self.assertNotIn('origen_preview_request',app.tools)

    def job(self,parent=''):
        return propose(self.owner.check,'blender','cube','acbfff',1000,parent)
    def stage(self):
        j=self.job()
        jid,pin=j['id'],j['pin']
        operator('claim',jid,pin)
        p=self.p/'test.png'
        meta=PngImagePlugin.PngInfo()
        meta.add_text('Private','SECRET LOCATION')
        Image.new('RGB',(32,32),'red').save(p,pnginfo=meta)
        res=prepare(jid,pin,p,p)
        return jid,res['image_sha256']

    def test_persistent_stop_and_exact_preview(self):
        from studio import local_control,inspect_image
        jid,pin=self.stage()
        self.assertEqual(sha(inspect_image(jid,pin)),pin)
        with self.assertRaises(PermissionError):inspect_image(jid,'bad')
        second=self.job()
        operator('release',jid,pin)
        self.assertEqual(local_control('pause')['cancelled'],2)
        self.assertTrue(local_control('status')['paused'])
        with self.assertRaises(PermissionError):self.job()
        with self.assertRaises(PermissionError):remote(self.owner.check,'collect',jid)
        self.assertFalse(local_control('resume')['paused'])
        with self.assertRaises(PermissionError):operator('claim',second['id'],second['pin'])
        self.assertEqual(self.job()['state'],'pending')

    def test_claim_once(self):
        j=self.job()
        with self.assertRaises(PermissionError):operator('claim',j['id'],'0'*64)
        operator('claim',j['id'],j['pin'])
        with self.assertRaises(PermissionError):operator('claim',j['id'],j['pin'])
        self.assertEqual(local_list()[0]['state'],'claimed')

    def test_scope(self):
        j=self.job()
        other=identity('243','other')
        self.r.register_pending(other,consent_ref='second',expires_at=time.time()+60)
        self.r.approve(other)
        with patch.object(self.t,'client_id','other'):
            self.assertFalse(remote(self.owner.check,'list')['jobs'])
            with self.assertRaises(PermissionError):remote(self.owner.check,'cancel',j['id'])
        self.assertEqual(remote(self.owner.check,'get',j['id'])['state'],'pending')

    def test_cancel(self):
        jid,pin=self.stage()
        remote(self.owner.check,'cancel',jid)
        with self.assertRaises(PermissionError):operator('release',jid,pin)
        with self.assertRaises(PermissionError):remote(self.owner.check,'collect',jid)

    def test_revocation(self):
        jid,pin=self.stage()
        operator('release',jid,pin)
        self.r.revoke(self.who)
        with self.assertRaises(PermissionError):remote(self.owner.check,'collect',jid)
        self.assertEqual(local_list()[0]['state'],'access_blocked')

    def test_inputs(self):
        for params in [('shell','cube','ffffff',80),('unity','cube','../file',80),('unreal','actor','000000',90),('unity','sphere','ffaaee',9999)]:
            with self.assertRaises(ValueError):propose(self.owner.check,*params)
        with self.assertRaises(PermissionError):self.job(self.job()['id'])

    def test_compare(self):
        r=Image.new('RGB',(32,32),'red')
        b=Image.new('RGB',(32,32),'blue')
        self.assertEqual(compare(r,b)[0]['mean_absolute_rgb_error'],170)
        self.assertEqual(adjust('0000ff',r,b),'4000bf')
        with self.assertRaises(ValueError):compare(r,Image.new('RGB',(30,80)))
        self.assertLessEqual(len(pack(Image.effect_noise((1024,1024),100).convert('RGB'))),950000)

    async def test_image_transfer(self):
        capture=bridge.Capture()
        with patch.dict(sys.modules,{'fastmcp.tools':SimpleNamespace(ToolResult=SimpleNamespace)}):
            register(GuardedTools(capture,self.owner),self.owner.check)
        self.assertEqual(len(capture.tools),4)
        jid,pin=self.stage()
        get=capture.tools['origen_preview_collect']
        with self.assertRaises(RuntimeError):await get(jid)
        with self.assertRaises(PermissionError):operator('release',jid,'0'*64)
        operator('release',jid,pin)
        result=await get(jid)
        raw=base64.b64decode(result.content[1].data)
        self.assertEqual(sha(raw),pin)
        self.assertNotIn(b'SECRET LOCATION',raw)
        self.assertEqual(result.content[1].type,'image')
        self.assertEqual(Image.open(io.BytesIO(raw)).size,(32,32))
        with self.assertRaises(RuntimeError):await get(jid)
        self.assertEqual(self.job(jid)['parent'],jid)

    def test_deadline(self):
        j=self.job()
        with patch('studio.time.time',return_value=j['expires']+1):
            with self.assertRaises(PermissionError):operator('claim',j['id'],j['pin'])

    def test_static_controls(self):
        page=_page('<details open><summary onclick="evil()">abc</summary><script>bad()</script></details>')
        self.assertIn('summary',page)
        self.assertNotIn('evil()',page)
        self.assertNotIn('bad()',page)
        self.assertIn('sandbox=""',page)

class Login(unittest.IsolatedAsyncioTestCase):
    setUpClass=classmethod(wire.fixtures.StrictIntegration.setUpClass.__func__)
    asyncSetUp=wire.fixtures.StrictIntegration.asyncSetUp
    token=wire.fixtures.StrictIntegration.token
    verify=wire.fixtures.StrictIntegration.verify
    dispatch=wire.fixtures.StrictIntegration.dispatch

    async def test_reviewed_app_action(self):
        from reviewed_view import reviewed_action
        from secure_interactions import RouteDenied,review_digest
        calls=[]
        async def tool(name,arguments,**kw):
            calls.append((name,arguments))
            return {'content':[{'type':'text','text':'checked'}]}
        self.f.call_tool=tool
        params=dict(server_id='a',name='look',arguments={})
        pin=review_digest(dict(app=self.ui.app_pins['a','look'],method='tools/call',params=params))
        async def act(consent,args=None):
            return await reviewed_action(self.ui,self.verify(),'a','look',args or {},action_pin=pin,confirm=consent)
        async def approve(html,ticket):
            self.assertIn('sandbox=""',html)
            self.assertEqual(ticket['params'],params)
            return True
        async def reject(html,ticket):return False
        async def changed(html,ticket):
            self.appdata['contents'][0]['text']='changed'
            return True
        with self.assertRaises(RouteDenied):await act(reject)
        with self.assertRaises(RouteDenied):await act(approve,{'x':1})
        self.assertFalse(calls)
        self.assertEqual((await act(approve))['content'][0]['text'],'checked')
        with self.assertRaises(RouteDenied):await act(changed)
        self.assertEqual(calls,[('look',{})])

    async def test_callback(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            port=s.getsockname()[1]
        p=wire.Wire.login(self)
        p.redirect=f'http://127.0.0.1:{port}/callback'
        url=p.begin()
        params=dict(state=parse_qs(urlsplit(url).query)['state'][0],code='fixture',iss=p.security.issuer)
        async def send(host,args,status):
            r,w=await asyncio.open_connection('127.0.0.1',port)
            w.write(f'GET /callback?{urlencode(args)} HTTP/1.1\r\nHost: {host}\r\n\r\n'.encode())
            data=await r.read()
            w.close()
            await w.wait_closed()
            self.assertIn(status,data)
            self.assertNotIn(b'fixture',data)
        async def browser(start):
            host=f'127.0.0.1:{port}'
            await send('wrong.invalid',params,b'400')
            await send(host,dict(params,state='wrong'),b'400')
            await send(host,params,b'200')
            return True
        self.assertEqual(await authorize(url,p,browser,8),p.redirect+'?'+urlencode(params))
        with self.assertRaises(OSError):await asyncio.open_connection('127.0.0.1',port)
