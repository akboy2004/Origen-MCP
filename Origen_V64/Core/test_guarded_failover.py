import asyncio
from contextlib import asynccontextmanager
from unittest.mock import patch
from test_failover_session import FailoverTests
from universal_router import RouteDenied

# Reuse the signed RSA fixture, not an actual external provider or SDK.
class GuardedTests(FailoverTests):
    def setup_guard(self):
        parent=self
        class Native:
            async def list_tools(self, **kw):
                parent.calls.append(('list',kw)); return parent.result
            async def call_tool(self,name,args,**kw):
                parent.calls.append((name,args))
                parent.late=kw.get('progress_callback')
                if parent.before_result: await parent.before_result(kw)
                return parent.result
            async def read_resource(self,uri):
                parent.calls.append(('read',uri)); return parent.result
        self.calls=[]; self.result={'content':[{'type':'text','text':'अ'},{'type':'image','data':'eA==','mimeType':'image/png'}],'structuredContent':{'ok':True}}; self.before_result=None; self.late=None
        @asynccontextmanager
        async def context():
            try: yield Native()
            finally: self.closed.append('guarded')
        patcher=patch('failover_session.HttpConnector',side_effect=lambda *a,**kw:context);patcher.start();self.addCleanup(patcher.stop)
    async def test_guard_native_and_close(self):
        self.setup_guard()
        async with self.f.new_session(self.login,guarded=True) as s:
            self.assertIs(await s.list_tools(cursor='abc'),self.result)
            self.assertIs(await s.call_tool('look',{'a':1}),self.result)
            self.assertIs(await s.read_resource('ui://fixture'),self.result)
            self.assertFalse(hasattr(s,'send_request'))
        with self.assertRaises(RouteDenied):await s.list_tools()
        self.assertEqual(len(self.calls),3)
    async def test_guard_revoke_before(self):
        self.setup_guard()
        async with self.f.new_session(self.login,guarded=True) as s:
            self.active=False
            with self.assertRaises(RouteDenied):await s.call_tool('look')
            self.active=True
            with self.assertRaises(RouteDenied):await s.list_tools()
        self.assertFalse(self.calls)
    async def test_guard_revoke_during(self):
        self.setup_guard()
        async def revoke(kw):self.active=False
        self.before_result=revoke
        async with self.f.new_session(self.login,guarded=True) as s:
            with self.assertRaises(RouteDenied):await s.call_tool('look')
        self.assertEqual(len(self.calls),1)
        self.assertEqual(len(self.logins),1)
    async def test_guard_progress(self):
        self.setup_guard(); seen=[]
        async def report(kw):await kw['progress_callback'](1,2,'real')
        async def receive(*a):seen.append(a)
        self.before_result=report
        async with self.f.new_session(self.login,guarded=True) as s:
            self.assertIs(await s.call_tool('look',progress_callback=receive),self.result)
            self.assertEqual(seen,[(1,2,'real')])
            with self.assertRaises(RouteDenied):await self.late(2,2,'late')
        self.assertEqual(len(seen),1)
    async def test_guard_progress_revoke(self):
        self.setup_guard(); seen=[]
        async def report(kw):
            self.active=False
            try:await kw['progress_callback'](1,2,'blocked')
            except RouteDenied:pass # upstream cannot suppress local revocation
        async def receive(*a):seen.append(a)
        self.before_result=report
        async with self.f.new_session(self.login,guarded=True) as s:
            with self.assertRaises(RouteDenied):await s.call_tool('look',progress_callback=receive)
        self.assertFalse(seen)
    async def test_guard_gate_change(self):
        self.setup_guard()
        async with self.f.new_session(self.login,guarded=True) as s:
            self.ok=False
            with self.assertRaises(RouteDenied):await s.list_tools()
        self.assertFalse(self.calls)
    async def test_guard_other_task(self):
        self.setup_guard()
        async with self.f.new_session(self.login,guarded=True) as s:
            with self.assertRaises(RouteDenied):await asyncio.create_task(s.list_tools())
            self.assertIs(await s.list_tools(),self.result)
        self.assertEqual(len(self.calls),1)
    async def test_guard_outage_no_switch(self):
        self.setup_guard()
        async with self.f.new_session(self.login,guarded=True) as s:
            self.status[self.a.url]='unavailable';self.t+=30
            with self.assertRaises(RouteDenied):await s.list_tools()
        self.assertFalse(self.calls);self.assertEqual(len(self.logins),1)
    async def test_guard_exception_no_retry(self):
        self.setup_guard()
        async def fail(kw):raise ConnectionError('uncertain')
        self.before_result=fail
        async with self.f.new_session(self.login,guarded=True) as s:
            with self.assertRaises(ConnectionError):await s.call_tool('look')
            with self.assertRaises(RouteDenied):await s.call_tool('look')
        self.assertEqual(len(self.calls),1);self.assertEqual(len(self.logins),1)
