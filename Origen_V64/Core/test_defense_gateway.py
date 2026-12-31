import asyncio
import json
import unittest
from gateway_security import Grant, LegacySessionBindings
from defense_gateway import DefenseGatewaySecurity
from universal_router import RouteDenied, ServerRoute
from integrated_gateway import IntegratedGateway
from unified_host import UnifiedHost
from test_gateway_security import ISS,AUD,OWNER,OTHER,Verifier,access
from test_capability_router import RichFixture


def make(**kw):
    return DefenseGatewaySecurity(ISS,AUD,{
        OWNER:(Grant('a','discover'),Grant('a','connect'),Grant('a','call',all_keys=True,required_scopes=frozenset({'write'}))),
        OTHER:(Grant('a','discover'),)}, **kw)

class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_default_paused(self):
        s=make(); v=Verifier(access())
        with self.assertRaises(RouteDenied):
            async with s.request(v): pass
        self.assertEqual(v.calls,0)
        s.resume()
        async with s.request(v) as h:
            self.assertTrue(await s.authorize(h,'a','call','look'))
    async def test_pause_invalidates_active_and_legacy(self):
        s=make(start_paused=False); v=Verifier(access()); b=LegacySessionBindings(s)
        async with s.request(v) as h:
            await b.bind(h,'private-session')
            s.pause(); self.assertFalse(await s.authorize(h,'a','call','look'))
            s.resume(); self.assertFalse(await s.authorize(h,'a','call','look'))
        async with s.request(v) as h:
            self.assertFalse(await b.check(h,'private-session'))
    async def test_pause_during_verifier(self):
        s=make(start_paused=False); entered=asyncio.Event(); go=asyncio.Event()
        async def verify(): entered.set(); await go.wait(); return access()
        async def job():
            async with s.request(verify): self.fail('stale request admitted')
        t=asyncio.create_task(job()); await entered.wait(); s.pause(); s.resume(); go.set()
        with self.assertRaises(RouteDenied): await t
        self.assertEqual(s.local_report()['active_requests'],0)
    async def test_pause_during_authorize(self):
        s=make(start_paused=False); entered=asyncio.Event(); go=asyncio.Event(); calls=0
        async def verify():
            nonlocal calls
            calls+=1
            if calls>1: entered.set(); await go.wait()
            return access()
        async with s.request(verify) as h:
            t=asyncio.create_task(s.authorize(h,'a','call','look')); await entered.wait()
            s.pause(); s.resume(); go.set(); self.assertFalse(await t)
    async def test_global_budget_before_verification(self):
        s=make(start_paused=False,global_burst=1,period=3600); v=Verifier(None)
        for _ in range(2):
            with self.assertRaises(RouteDenied):
                async with s.request(v): pass
        self.assertEqual(v.calls,1)
        self.assertEqual(s.local_report()['counts']['global_rate_limited'],1)
    async def test_owner_budget_isolated(self):
        s=make(start_paused=False,owner_burst=1,period=3600)
        async with s.request(Verifier(access())): pass
        with self.assertRaises(RouteDenied):
            async with s.request(Verifier(access(credential_id='new-token'))): pass
        async with s.request(Verifier(access(OTHER))): pass
    async def test_owner_concurrency(self):
        s=make(start_paused=False,owner_active=1)
        async with s.request(Verifier(access())):
            with self.assertRaises(RouteDenied):
                async with s.request(Verifier(access())): pass
            async with s.request(Verifier(access(OTHER))): pass
        self.assertEqual(s.local_report()['active_requests'],0)
    async def test_log_redaction_and_bound(self):
        s=make(start_paused=False,event_capacity=5,alert_threshold=2)
        async with s.request(Verifier(access(credential_id='VERY_PRIVATE_TOKEN'))) as h:
            for _ in range(4): self.assertFalse(await s.authorize(h,'private-server','call','private-tool'))
        r=s.local_report(); data=json.dumps(r)
        self.assertTrue(r['recent_denial_threshold_reached']); self.assertEqual(len(r['events']),5)
        self.assertGreater(r['events_dropped'],0)
        for secret in ('VERY_PRIVATE_TOKEN','private-server','private-tool','client-a','"owner"','issuer.example'):
            self.assertNotIn(secret,data)
        r['events'][0]['event']='modified'; self.assertNotEqual(s.local_report()['events'][0]['event'],'modified')
    async def test_scope_and_revocation(self):
        s=make(start_paused=False); v=Verifier(access())
        async with s.request(v) as h:
            v.current=access(scopes=frozenset({'read'}))
            self.assertFalse(await s.authorize(h,'a','call','look'))
            s.revoke_identity(OWNER); s.enable_identity(OWNER)
            self.assertFalse(await s.authorize(h,'a','discover'))
    async def test_unified_native_result(self):
        s=make(start_paused=False); f=RichFixture()
        g=UnifiedHost(IntegratedGateway(s,[ServerRoute('a',f.connect,allow_all_tools=True)],{},{}))
        self.addAsyncCleanup(g.close)
        v=Verifier(access()); p={'server_id':'a','name':'look'}
        self.assertIs(await g.dispatch(v,'tools/call',p),f.result)
        s.pause()
        with self.assertRaises(RouteDenied): await g.dispatch(v,'tools/call',p)
    async def test_cleanup_on_cancel(self):
        s=make(start_paused=False); ready=asyncio.Event()
        async def run():
            async with s.request(Verifier(access())): ready.set(); await asyncio.sleep(60)
        t=asyncio.create_task(run()); await ready.wait();t.cancel()
        with self.assertRaises(asyncio.CancelledError):await t
        self.assertEqual(s.local_report()['active_requests'],0)
    def test_invalid_settings(self):
        for kw in ({'global_burst':True},{'period':float('nan')},{'owner_active':0},{'alert_threshold':999999},{'start_paused':1}):
            with self.assertRaises(ValueError):make(**kw)
