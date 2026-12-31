import asyncio
import contextvars
import unittest
from contextlib import asynccontextmanager
from persistent_router import PersistentRouter, PoolPolicy
from universal_router import ServerRoute, RouteDenied, RouteBusy, RouteFailure
from test_universal_router import Fixture

class PoolTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.f=Fixture(); self.g=Fixture('b'); self.allowed=True
        self.partition='owner-credential-1'; self.routers=[]
    async def asyncTearDown(self):
        for router in self.routers: self.assertTrue(await router.aclose())
    def make(self,*,policy=None,partition=None,capacity=8,routes=None,policies=None,auth=None):
        router=PersistentRouter(routes or [ServerRoute('a',self.f.connect,allow_all_tools=True),ServerRoute('b',self.g.connect,allow_all_tools=True)],auth or (lambda *a:self.allowed),pool_policies=policies if policies is not None else {'a':policy or PoolPolicy()},partition=partition or (lambda p,s:p),max_connections=capacity)
        self.routers.append(router); return router
    async def test_reuse_native_identity(self):
        r=self.make()
        for _ in range(3): self.assertIs(await r.call_tool('owner','a','look'),self.f.result)
        self.assertEqual(self.f.opened,1); self.assertEqual(r.health()['reuses'],2)
        self.assertEqual(self.f.pages,6) # fresh discovery default
    async def test_distinct_partitions(self):
        r=self.make(); await r.call_tool('owner','a','look'); await r.call_tool('second','a','look')
        self.assertEqual(self.f.opened,2)
    async def test_credential_rotation_partitions(self):
        r=self.make(partition=lambda *a:self.partition)
        await r.call_tool('owner','a','look'); self.partition='owner-credential-2'; await r.call_tool('owner','a','look')
        self.assertEqual(self.f.opened,2)
    async def test_no_pool_route_unchanged(self):
        r=self.make()
        for _ in range(2): await r.call_tool('owner','b','look')
        self.assertEqual((self.g.opened,self.g.closed),(2,2))
    async def test_idle_expiry(self):
        r=self.make(policy=PoolPolicy(idle_seconds=.02)); await r.call_tool('owner','a','look')
        for _ in range(100):
            if self.f.closed: break
            await asyncio.sleep(.01)
        self.assertEqual(self.f.closed,1); await r.call_tool('owner','a','look'); self.assertEqual(self.f.opened,2)
    async def test_no_mutation_retry_then_reconnect(self):
        r=self.make(); old=self.f.call_tool
        async def fail(*a,**k): self.f.calls.append('attempt'); raise RuntimeError('secret')
        self.f.call_tool=fail
        with self.assertRaises(RouteFailure): await r.call_tool('owner','a','modify')
        self.assertEqual(self.f.calls,['attempt']); self.f.call_tool=old
        await r.call_tool('owner','a','look'); self.assertEqual(self.f.opened,2)
    async def test_cancel_retires(self):
        r=self.make(); self.f.pause=asyncio.Event()
        task=asyncio.create_task(r.call_tool('owner','a','modify'))
        while not self.f.calls: await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError): await task
        self.f.pause.set(); await r.call_tool('owner','a','look'); self.assertEqual(self.f.opened,2)
    async def test_denied_cannot_reuse(self):
        r=self.make(); await r.call_tool('owner','a','look'); self.allowed=False
        with self.assertRaises(RouteDenied): await r.call_tool('owner','a','look')
        self.assertEqual(len(self.f.calls),1)
    async def test_partition_change_before_call(self):
        r=self.make(partition=lambda *a:self.partition); old=self.f.list_tools
        async def changed(cursor=None):
            result=await old(cursor)
            if cursor: self.partition='different'
            return result
        self.f.list_tools=changed
        with self.assertRaises(RouteDenied): await r.call_tool('owner','a','modify')
        self.assertEqual(self.f.calls,[])
    async def test_cache_hit_and_invalidation(self):
        r=self.make(policy=PoolPolicy(discovery_ttl=10)); await r.call_tool('owner','a','look'); await r.call_tool('owner','a','look')
        self.assertEqual(self.f.pages,2); self.assertEqual(r.health()['cache_hits'],1)
        r.invalidate_discovery('a'); await r.call_tool('owner','a','look'); self.assertEqual(self.f.pages,4)
    async def test_cache_miss_refreshes_dynamic_tool(self):
        r=self.make(policy=PoolPolicy(discovery_ttl=10)); await r.call_tool('owner','a','look')
        async def changed(cursor=None): return {'tools':[{'name':'new'}]}
        self.f.list_tools=changed; await r.call_tool('owner','a','new'); self.assertEqual(self.f.calls[-1],('new',{}))
    async def test_explicit_listing_refresh_and_no_mutation(self):
        r=self.make(policy=PoolPolicy(discovery_ttl=10)); items=await r.list_tools('owner','a'); items[0]['name']='fake'
        await r.call_tool('owner','a','look'); self.assertEqual(self.f.pages,2)
        await r.list_tools('owner','a'); self.assertEqual(self.f.pages,4)
    async def test_invalidation_during_listing(self):
        r=self.make(policy=PoolPolicy(discovery_ttl=10)); old=self.f.list_tools
        async def changed(cursor=None):
            result=await old(cursor); r.invalidate_discovery('a'); return result
        self.f.list_tools=changed
        await r.call_tool('owner','a','look'); await r.call_tool('owner','a','look'); self.assertEqual(self.f.pages,4)
    async def test_capacity_does_not_evict_active(self):
        r=self.make(capacity=1,policies={'a':PoolPolicy(),'b':PoolPolicy()}); self.f.pause=asyncio.Event()
        t=asyncio.create_task(r.call_tool('owner','a','look'))
        while not self.f.calls: await asyncio.sleep(0)
        try:
            with self.assertRaises(RouteBusy): await r.call_tool('owner','b','look')
            self.assertEqual(self.g.opened,0)
        finally: self.f.pause.set(); await t
        await r.call_tool('owner','b','look'); self.assertEqual(self.f.closed,1)
    async def test_parallel_routes(self):
        r=self.make(policies={'a':PoolPolicy(),'b':PoolPolicy()}); self.f.pause=asyncio.Event()
        t=asyncio.create_task(r.call_tool('owner','a','look'))
        while not self.f.calls: await asyncio.sleep(0)
        try: self.assertIs(await r.call_tool('owner','b','look'),self.g.result)
        finally: self.f.pause.set(); await t
    async def test_worker_context_and_same_task_close(self):
        secret=contextvars.ContextVar('secret',default=None); token=secret.set('request-only'); seen=[]
        @asynccontextmanager
        async def connect():
            seen.append((asyncio.current_task(),secret.get()))
            try: yield self.f
            finally: seen.append((asyncio.current_task(),secret.get()))
        try:
            r=self.make(routes=[ServerRoute('a',connect,allow_all_tools=True)]); await r.call_tool('owner','a','look'); await r.aclose()
            self.assertEqual(seen[0],seen[1]); self.assertIsNone(seen[0][1])
        finally: secret.reset(token)
    async def test_connect_cooldown(self):
        attempts=[]
        @asynccontextmanager
        async def connect():
            attempts.append(1); raise RuntimeError('secret'); yield
        r=self.make(routes=[ServerRoute('a',connect,allow_all_tools=True)],policy=PoolPolicy(reconnect_delay=.05))
        with self.assertRaises(RouteFailure): await r.call_tool('owner','a','look')
        with self.assertRaises(RouteBusy): await r.call_tool('owner','a','look')
        self.assertEqual(len(attempts),1); await asyncio.sleep(.06)
        with self.assertRaises(RouteFailure): await r.call_tool('owner','a','look')
        self.assertEqual(len(attempts),2)
    async def test_progress_native(self):
        r=self.make(); events=[]
        async def cb(*a): events.append(a)
        await r.call_tool('owner','a','look',progress_callback=cb); self.assertEqual(events,[(1,2,'working')])
    async def test_close_refuses_new_requests(self):
        r=self.make(); await r.call_tool('owner','a','look'); self.assertTrue(await r.aclose())
        with self.assertRaises(RouteFailure): await r.call_tool('owner','a','look')
        self.assertEqual(self.f.closed,1)
    async def test_invalid_config(self):
        with self.assertRaises(ValueError): PoolPolicy(idle_seconds=float('nan'))
        with self.assertRaises(ValueError): PersistentRouter([ServerRoute('a',self.f.connect)],lambda *a:True,pool_policies={'a':PoolPolicy()})

    async def test_workflow_call_does_not_require_discover_grant(self):
        r=self.make(auth=lambda p,s,a,t:a!='discover')
        async with r.workflow('owner','a') as w:
            self.assertIs(await w.call_tool('look'),self.f.result)
    async def test_v10_partition_revocation_and_scope(self):
        import time
        from gateway_security import GatewaySecurity, VerifiedAccess, Grant
        from persistent_router import gateway_partition
        identity=('issuer','owner','client'); scopes=frozenset({'a','b'})
        security=GatewaySecurity('issuer','aud',{identity:(Grant('a','call',all_keys=True),)})
        async def verify(): return VerifiedAccess(*identity,frozenset({'aud'}),scopes,time.time()+300,'cred')
        r=self.make(auth=security.authorize,partition=gateway_partition(security))
        async with security.request(verify) as h:
            await r.call_tool(h,'a','look')
        async with security.request(verify) as h:
            await r.call_tool(h,'a','look')
        self.assertEqual(self.f.opened,1)
        scopes=frozenset({'a'})
        async with security.request(verify) as h:
            await r.call_tool(h,'a','look')
        self.assertEqual(self.f.opened,2)
        security.revoke_identity(identity); security.enable_identity(identity)
        async with security.request(verify) as h:
            await r.call_tool(h,'a','look')
        self.assertEqual(self.f.opened,3)
    async def test_single_session_route_closes_prior_partition(self):
        r=self.make(); await r.call_tool('owner','a','look'); await r.call_tool('other','a','look')
        self.assertEqual((self.f.opened,self.f.closed),(2,1))
