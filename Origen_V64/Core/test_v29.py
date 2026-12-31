import asyncio, json, tempfile, time, unittest
from pathlib import Path
import httpx
from gateway_security import VerifiedAccess, Grant, GatewaySecurity
from oauth_introspection import IntrospectionVerifier
from task_recovery import TaskRecovery
from protocol_extensions import VERSION,TASK_EXTENSION
from universal_router import RouteDenied,RouteFailure,RouteBusy
import test_protocol_extensions as fixture

class RecoveryTests(fixture.ExtensionsTests):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.dir=Path(self.tmp.name)/'private'; self.dir.mkdir(mode=0o700)
        self.key=b'k'*32; self.epoch='deployment-A'; self.recovery=self.make()
        self.addCleanup(lambda:self.recovery.close())
    def make(self,**kw):return TaskRecovery(self.g,self.dir,self.key,upstream_epoch=self.epoch,durable_upstream_reviewed=True,**kw)
    async def remembered(self):
        async with self.task() as scope:
            h=await self.recovery.remember(scope)
            self.assertEqual(h,await self.recovery.remember(scope))
        return h
    async def poll(self,h,verify=None):return await self.recovery.poll(verify or self.verify,h,protocol=VERSION,extensions={TASK_EXTENSION},dispatch=self.dispatch)
    async def test_recovery_reopen_new_credential(self):
        h=await self.remembered(); self.recovery.close(); self.recovery=self.make()
        async def refreshed():return VerifiedAccess(*self.ident,frozenset({'aud'}),frozenset(),time.time()+100,'new-credential')
        self.result={'resultType':'complete','taskId':'server-task','status':'completed','result':{'content':[{'type':'image','data':'AAAA','mimeType':'image/png'}],'structuredContent':{'name':'नमस्ते'}}}
        self.assertIs(await self.poll(h,refreshed),self.result)
        self.assertEqual([x[0] for x in self.calls],['tools/call','tasks/get'])
        self.assertNotIn(b'server-task',(self.dir/(h+'.remote')).read_bytes())
    async def test_recovery_foreign_owner_no_connect(self):
        h=await self.remembered(); other=('issuer','other','client')
        self.g.security=GatewaySecurity('issuer','aud',{other:(Grant('a','connect'),Grant('a','call',all_keys=True))})
        async def foreign():return VerifiedAccess(*other,frozenset({'aud'}),frozenset(),time.time()+100,'foreign')
        with self.assertRaises(RouteDenied):await self.poll(h,foreign)
        self.assertEqual(self.opened,1)
    async def test_recovery_epoch_change(self):
        h=await self.remembered(); self.recovery.close(); self.epoch='deployment-B'; self.recovery=self.make()
        with self.assertRaises(RouteDenied):await self.poll(h)
    async def test_recovery_tamper(self):
        h=await self.remembered(); p=self.dir/(h+'.remote'); raw=p.read_bytes(); p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaises(RouteDenied):await self.poll(h)
    async def test_recovery_revoked(self):
        h=await self.remembered(); self.sec.revoke_identity(self.ident)
        with self.assertRaises(RouteDenied):await self.poll(h)
        self.assertEqual(self.opened,1)
    async def test_recovery_forget(self):
        h=await self.remembered(); await self.recovery.forget(self.verify,h)
        with self.assertRaises(RouteDenied):await self.poll(h)
    async def test_recovery_wrong_result(self):
        h=await self.remembered(); self.result['taskId']='other'
        with self.assertRaises(RouteFailure):await self.poll(h)
    async def test_recovery_unreviewed(self):
        with self.assertRaises(ValueError):TaskRecovery(self.g,self.dir,self.key,upstream_epoch='a')
    async def test_recovery_config_change(self):
        h=await self.remembered();self.cfg.write_text(self.cfg.read_text()+' ')
        with self.assertRaises(RouteDenied):await self.poll(h)
    async def test_recovery_expired_record(self):
        h=await self.remembered(); rec=self.recovery._read(h);rec['expires']=0;self.recovery._write(rec)
        with self.assertRaises(RouteDenied):await self.poll(h)

class IntrospectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data=dict(active=True,iss='https://issuer.example',aud=['https://resource.example/mcp'],token_type='Bearer',sub='owner',client_id='chat-client',scope='read write',exp=time.time()+100)
        self.calls=[];self.status=200;self.raw=None;self.headers={'content-type':'application/json'}
        async def handler(req):
            self.calls.append(req)
            return httpx.Response(self.status,headers=self.headers,content=self.raw if self.raw is not None else json.dumps(self.data).encode())
        self.v=IntrospectionVerifier(issuer=self.data['iss'],audience=self.data['aud'][0],endpoint='https://issuer.example/introspect',client_id='resource',client_secret='secret',access_only_reviewed=True,transport=httpx.MockTransport(handler))
    async def test_valid_and_revoked(self):
        verify=self.v.bind('opaque-token'); a=await verify(); self.assertEqual(a.subject,'owner');self.assertEqual(a.scopes,frozenset({'read','write'}));self.assertNotIn('opaque-token',repr(a))
        self.assertIn(b'token=opaque-token',self.calls[0].content);self.assertTrue(self.calls[0].headers['authorization'].startswith('Basic '))
        self.data['active']=False
        with self.assertRaises(RouteDenied):await verify()
        self.assertEqual(len(self.calls),2)
    async def test_null_confirmation_rejected(self):
        self.data['cnf']=None
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_wrong_audience(self):
        self.data['aud']=['other']
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_wrong_issuer(self):
        self.data['iss']='https://other.example'
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_expired_and_future(self):
        self.data['exp']=0
        with self.assertRaises(RouteDenied):await self.v.verify('token')
        self.data['exp']=time.time()+100; self.data['nbf']=time.time()+50
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_redirect_rejected(self):
        self.status=302;self.headers['location']='https://other.example'
        with self.assertRaises(RouteDenied):await self.v.verify('token')
        self.assertEqual(len(self.calls),1)
    async def test_duplicate_key(self):
        self.raw=b'{"active":false,"active":true}'
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_wrong_token_type(self):
        self.data['token_type']='refresh_token'
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_sender_constraint(self):
        self.data['cnf']={'jkt':'key'}
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_oversized(self):
        self.raw=b'x'*65537
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_missing_identity(self):
        del self.data['sub']
        with self.assertRaises(RouteDenied):await self.v.verify('token')
    async def test_unreviewed(self):
        with self.assertRaises(ValueError):IntrospectionVerifier(issuer='https://issuer.example',audience='aud',endpoint='https://issuer.example/introspect',client_id='a',client_secret='b')
