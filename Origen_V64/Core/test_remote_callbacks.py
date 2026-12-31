import asyncio, unittest
from remote_callbacks import CallbackBridge, RouteDenied

async def yes(*args):return True
async def no(*args):return False
async def echo(p):return p
class Tests(unittest.IsolatedAsyncioTestCase):
    def bridge(self,**kw):return CallbackBridge(**({'authorize':yes,'consent':yes,'handlers':{'sampling/createMessage':echo}}|kw))
    async def test_native(self):
        b=self.bridge(); data={'content':[{'type':'image','data':'aGVsbG8=','mimeType':'image/png'}], 'x':{'a':1}}
        async with b.request(): self.assertIs(await b.invoke('sampling/createMessage',data),data)
    async def test_inactive(self):
        b=self.bridge()
        with self.assertRaises(RouteDenied):await b.invoke('sampling/createMessage',{})
    async def test_one_use(self):
        b=self.bridge()
        async with b.request():pass
        with self.assertRaises(RouteDenied):
            async with b.request():pass
    async def test_unknown(self):
        b=self.bridge()
        async with b.request():
            with self.assertRaises(RouteDenied):await b.invoke('roots/list')
    async def test_no_consent(self):
        b=self.bridge(consent=no)
        async with b.request():
            with self.assertRaises(RouteDenied):await b.invoke('sampling/createMessage')
    async def test_no_auth(self):
        b=self.bridge(authorize=no)
        with self.assertRaises(RouteDenied):
            async with b.request():pass
    async def test_revoke_after_consent(self):
        state={'ok':True}; called=[]
        async def auth():return state['ok']
        async def consent(*a):state['ok']=False;return True
        async def handler(p):called.append(p)
        b=self.bridge(authorize=auth,consent=consent,handlers={'sampling/createMessage':handler})
        async with b.request():
            with self.assertRaises(RouteDenied):await b.invoke('sampling/createMessage')
        self.assertEqual(called,[])
    async def test_revoke_after_result(self):
        state={'ok':True}
        async def auth():return state['ok']
        async def handler(p):state['ok']=False;return p
        b=self.bridge(authorize=auth,handlers={'sampling/createMessage':handler})
        async with b.request():
            with self.assertRaises(RouteDenied):await b.invoke('sampling/createMessage')
    async def test_isolation(self):
        a=self.bridge(); b=self.bridge()
        async with a.request():
            with self.assertRaises(RouteDenied):await b.invoke('sampling/createMessage')
    async def test_concurrent_budget(self):
        gate=asyncio.Event();entered=asyncio.Event()
        async def handler(p):entered.set();await gate.wait();return p
        b=self.bridge(max_pending=1,handlers={'sampling/createMessage':handler})
        async with b.request():
            t=asyncio.create_task(b.invoke('sampling/createMessage',1));await entered.wait()
            with self.assertRaises(RouteDenied):await b.invoke('sampling/createMessage',2)
            gate.set();self.assertEqual(await t,1)
    async def test_cancel_cleanup(self):
        entered=asyncio.Event()
        async def handler(p):
            if p==1:entered.set();await asyncio.Event().wait()
            return p
        b=self.bridge(max_pending=1,handlers={'sampling/createMessage':handler})
        async with b.request():
            t=asyncio.create_task(b.invoke('sampling/createMessage',1));await entered.wait();t.cancel()
            with self.assertRaises(asyncio.CancelledError):await t
            self.assertEqual(await b.invoke('sampling/createMessage',2),2)
    async def test_advertise(self):
        b=self.bridge(handlers={'elicitation/create':echo,'roots/list':echo})
        async with b.request():
            kw=b.sdk_kwargs(dict);self.assertEqual(set(kw),{'elicitation_callback','list_roots_callback'})
            self.assertEqual(await kw['elicitation_callback'](None,{'action':'decline'}),{'action':'decline'})
        self.assertEqual((await kw['list_roots_callback'](None))['code'],-32603)
