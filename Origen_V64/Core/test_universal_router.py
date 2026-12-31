import asyncio
import unittest
from contextlib import asynccontextmanager
from universal_router import UniversalRouter,ServerRoute,RouteDenied,RouteFailure,RouteBusy

class Fixture:
    def __init__(self, label='a'):
        self.label=label; self.opened=0; self.closed=0; self.calls=[]; self.pause=None; self.pages=0
        self.result={'content':[{'type':'text','text':'original नमस्ते'},{'type':'image','data':'YWJj','mimeType':'image/png'}], 'structuredContent':{'x':1},'isError':False,'_meta':{'x':'private'}}
    @asynccontextmanager
    async def connect(self):
        self.opened+=1
        try: yield self
        finally: self.closed+=1
    async def list_tools(self,cursor=None):
        self.pages+=1
        if cursor is None: return {'tools':[{'name':'look','inputSchema':{'type':'object'}}],'nextCursor':'two'}
        return {'tools':[{'name':'modify','inputSchema':{'type':'object'}}]}
    async def call_tool(self,name,arguments,progress_callback=None):
        self.calls.append((name,arguments))
        if progress_callback: await progress_callback(1,2,'working')
        if self.pause: await self.pause.wait()
        return self.result

class RouterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.a=Fixture(); self.b=Fixture('b'); self.allowed=True
        self.router=UniversalRouter([ServerRoute('a',self.a.connect,frozenset({'look'})),ServerRoute('b',self.b.connect,allow_all_tools=True)],lambda p,s,a,t:self.allowed and p=='owner')
    async def test_route_separation_native_parity(self):
        self.assertIs(await self.router.call_tool('owner','a','look',{'q':'é'}),self.a.result)
        self.assertIs(await self.router.call_tool('owner','b','look'),self.b.result)
        self.assertEqual(self.a.calls,[('look',{'q':'é'})]); self.assertEqual(self.b.calls,[('look',{})]); self.assertEqual(self.a.closed,1)
    async def test_listing_filters_and_pagination(self):
        self.assertEqual([i['name'] for i in await self.router.list_tools('owner','a')],['look'])
        self.assertEqual([i['name'] for i in await self.router.list_tools('owner','b')],['look','modify'])
        self.assertEqual(self.b.pages,2)
    async def test_deny_before_connect(self):
        for p,s,t in [('guest','a','look'),('owner','a','modify'),('owner','unknown','look')]:
            with self.assertRaises(RouteDenied): await self.router.call_tool(p,s,t)
        self.assertEqual(self.a.opened,0)
    async def test_deny_after_discovery(self):
        old=self.a.list_tools
        async def list_tools(cursor=None):
            data=await old(cursor); self.allowed=False; return data
        self.a.list_tools=list_tools
        with self.assertRaises(RouteDenied): await self.router.call_tool('owner','a','look')
        self.assertEqual(self.a.calls,[]); self.assertEqual(self.a.closed,1)
    async def test_revoke_before_result(self):
        old=self.a.call_tool
        async def call(*a,**kw):
            result=await old(*a,**kw); self.allowed=False; return result
        self.a.call_tool=call
        with self.assertRaises(RouteDenied): await self.router.call_tool('owner','a','look')
        self.assertEqual(len(self.a.calls),1)
    async def test_error_native_no_retry(self):
        self.a.result['isError']=True
        self.assertIs(await self.router.call_tool('owner','a','look'),self.a.result)
        self.assertEqual(len(self.a.calls),1)
    async def test_transport_failure_no_retry(self):
        async def fail(*a,**kw):
            self.a.calls.append(1); raise RuntimeError('secret traceback')
        self.a.call_tool=fail
        with self.assertRaisesRegex(RouteFailure,'inspect local logs') as ctx: await self.router.call_tool('owner','a','look')
        self.assertNotIn('secret',str(ctx.exception)); self.assertEqual(len(self.a.calls),1)
    async def test_progress(self):
        events=[]
        async def callback(*a): events.append(a)
        await self.router.call_tool('owner','a','look',progress_callback=callback)
        self.assertEqual(events,[(1,2,'working')])
    async def test_parallel_and_cancellation(self):
        self.a.pause=asyncio.Event(); task=asyncio.create_task(self.router.call_tool('owner','a','look'))
        await asyncio.sleep(0)
        self.assertIs(await self.router.call_tool('owner','b','modify'),self.b.result)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError): await task
        self.assertEqual(self.a.opened,self.a.closed)
        self.a.pause.set(); await self.router.call_tool('owner','a','look')
    async def test_pending_cap(self):
        r=UniversalRouter([ServerRoute('a',self.a.connect,allow_all_tools=True)],lambda *a:True,max_pending=1)
        self.a.pause=asyncio.Event(); task=asyncio.create_task(r.call_tool('o','a','look')); await asyncio.sleep(0)
        with self.assertRaises(RouteBusy): await r.call_tool('o','a','look')
        self.a.pause.set(); await task
    async def test_pagination_loop(self):
        async def bad(**kw): return {'tools':[],'nextCursor':'same'}
        self.a.list_tools=bad
        with self.assertRaises(RouteFailure): await self.router.list_tools('owner','a')
    async def test_duplicate_names(self):
        async def bad(**kw): return {'tools':[{'name':'look'},{'name':'look'}]}
        self.a.list_tools=bad
        with self.assertRaises(RouteFailure): await self.router.list_tools('owner','a')
    async def test_size_rejected_not_truncated(self):
        r=UniversalRouter([ServerRoute('a',self.a.connect,allow_all_tools=True,max_result_bytes=300,max_argument_bytes=20)],lambda *a:True)
        with self.assertRaises(RouteFailure): await r.call_tool('o','a','look',{'a':'x'*40})
        self.a.result['content'][0]['text']='x'*400
        with self.assertRaises(RouteFailure): await r.call_tool('o','a','look')
        self.assertEqual(len(self.a.result['content'][0]['text']),400)
    async def test_auth_callback_fail_closed(self):
        for auth in [lambda *a:'yes',lambda *a:None]:
            r=UniversalRouter([ServerRoute('a',self.a.connect,allow_all_tools=True)],auth)
            with self.assertRaises(RouteDenied): await r.call_tool('o','a','look')
        self.assertEqual(self.a.opened,0)
    async def test_per_tool_auth_discovery(self):
        r=UniversalRouter([ServerRoute('a',self.a.connect,allow_all_tools=True)],lambda p,s,a,t:t!='modify')
        self.assertEqual([t['name'] for t in await r.list_tools('o','a')],['look'])
    async def test_list_servers(self):
        self.assertEqual(await self.router.list_servers('guest'),[])
        self.assertEqual(await self.router.list_servers('owner'),['a','b'])
    async def test_duplicate_routes(self):
        with self.assertRaises(ValueError): UniversalRouter([ServerRoute('a',self.a.connect),ServerRoute('a',self.b.connect)],lambda *a:True)
    async def test_snapshot(self):
        args={'nested':[1]}; old=self.a.list_tools
        async def list_tools(cursor=None): args['nested'].append(2); return await old(cursor)
        self.a.list_tools=list_tools
        await self.router.call_tool('owner','a','look',args)
        self.assertEqual(self.a.calls[0][1],{'nested':[1]})
