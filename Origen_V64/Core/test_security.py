import asyncio
import unittest
from types import SimpleNamespace
from security_core import Admission, BusyError, discover_tools, validate_arguments, bound_result
from security_probe import run

class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_pagination(self):
        class Session:
            async def list_tools(self,cursor=None):
                return SimpleNamespace(tools=[SimpleNamespace(name='a' if cursor is None else 'b')],nextCursor='next' if cursor is None else None)
        self.assertEqual(set(await discover_tools(Session())), {'a','b'})
    async def test_repeated_cursor(self):
        class Session:
            async def list_tools(self,cursor=None):
                return SimpleNamespace(tools=[],nextCursor='next')
        with self.assertRaises(RuntimeError):
            await discover_tools(Session())
    async def test_queue_bound(self):
        a=Admission(maximum=1); lock=asyncio.Lock()
        async with a.enter(lock):
            with self.assertRaises(BusyError):
                async with a.enter(lock): pass
        self.assertEqual(a.pending,0); self.assertFalse(lock.locked())
    async def test_queue_timeout_cleanup(self):
        a=Admission(queue_timeout=.01); lock=asyncio.Lock(); await lock.acquire()
        with self.assertRaises(BusyError):
            async with a.enter(lock): pass
        self.assertEqual(a.pending,0); self.assertTrue(lock.locked()); lock.release()
    async def test_cancel_cleanup(self):
        a=Admission(); lock=asyncio.Lock(); entered=asyncio.Event()
        async def work():
            async with a.enter(lock):
                entered.set(); await asyncio.sleep(10)
        t=asyncio.create_task(work()); await entered.wait(); t.cancel()
        with self.assertRaises(asyncio.CancelledError): await t
        self.assertEqual(a.pending,0); self.assertFalse(lock.locked())

class SyncTests(unittest.TestCase):
    schema={'type':'object','properties':{'x':{'type':'integer','minimum':1}},'required':['x']}
    def test_schema_valid(self): validate_arguments(self.schema,{'x':1})
    def test_schema_bad(self):
        for args in ({},{'x':0},{'x':'1'},{'x':1,'other':1},{'x':float('nan')}):
            with self.assertRaises(ValueError): validate_arguments(self.schema,args)
    def test_external_ref(self):
        with self.assertRaises(ValueError): validate_arguments({'$ref':'http://127.0.0.1/private'}, {})
    def test_output_size(self):
        r=SimpleNamespace(model_dump_json=lambda:'12345')
        self.assertIs(bound_result(r,5),r)
        with self.assertRaises(ValueError): bound_result(r,4)
    def test_probe_no_remote(self):
        for url in ('https://example.com/mcp','http://127.0.0.1@example.com/mcp','http://127.0.0.1/mcp?token=secret'):
            with self.assertRaises(ValueError): run(url)
    def test_probe_status(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        from email.message import Message
        headers=Message(); headers['WWW-Authenticate']='Bearer'
        class Opener:
            def open(self,req,timeout): raise HTTPError(req.full_url,401,'Unauthorized',headers,None)
        with patch('security_probe.urllib.request.build_opener',return_value=Opener()):
            result=run(); self.assertTrue(result['negative_gate_passed']); self.assertEqual(len(result['checks']),10); self.assertFalse(result['public_release_approved'])
