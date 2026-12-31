"""Defensive regression cases; no external targets or real credentials."""
import asyncio
import hashlib
import os
import random
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from security_core import (Admission, BusyError, bounded_json, schema_payload,
                           validate_isolated, discover_tools, bound_result)
from executable_policy import trusted_uvx
from personal_host import check_anonymous, validate_loopback_url
from security_probe import run


class PayloadTests(unittest.TestCase):
    def test_shape_depth_cycle_and_bytes(self):
        cycle = []; cycle.append(cycle)
        deep = 0
        for _ in range(40): deep = [deep]
        for value in (cycle, deep, ['x'] * 13000, '\U0001f600'*100, 1 << 1025, float('inf'), {1:'x'}):
            with self.subTest(type=type(value).__name__), self.assertRaises(ValueError):
                bounded_json(value, 1000)

    def test_seeded_json_fuzz(self):
        rng = random.Random(32026)
        for _ in range(250):
            n = rng.randrange(1, 140)
            data = {'x': 'अ' * n, 'n': rng.randrange(-10000,10000)}
            expected = len(__import__('json').dumps(data, ensure_ascii=True, separators=(',',':')).encode())
            cap = rng.randrange(1, 1000)
            if expected > cap:
                with self.assertRaises(ValueError): bounded_json(data, cap)
            else:
                self.assertEqual(len(bounded_json(data, cap)), expected)

    def test_schema_metadata_and_reference_targets(self):
        good = {'type':'object','properties':{'id':{'$ref':'#/$defs/id'}},'$defs':{'id':{'type':'integer'}}}
        schema_payload(good, {'id':1})
        for bad in ({'$schema':'https://invalid.example/schema'},
                    {'$id':'https://invalid.example/'},
                    {'$ref':'#/$defs/nonexistent'},
                    {'$ref':'#/default','default':{'$ref':'https://invalid.example/'}},
                    {'properties':{'x':{'$dynamicRef':'#x'}}},
                    {'properties':{'x':{'$schema':'http://json-schema.org/draft-07/schema#'}}},
                    {'$ref':'#/%24defs/x','$defs':{'x':{'type':'string'}}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError): schema_payload(bad)

    def test_schema_only_size_cap(self):
        with self.assertRaises(ValueError): schema_payload({'description':'x'*256001})

    def test_result_unicode_byte_limit(self):
        with self.assertRaises(ValueError): bound_result(SimpleNamespace(model_dump_json=lambda:'अ'*10), 20)

    def test_loopback_only_both_probes(self):
        for bad in ('http://127.0.0.1/mcp','http://127.0.0.1:8767/mcp#x','http://localhost:8767/mcp',
                    'http://127.0.0.1:8767@localhost:8767/mcp','http://127.0.0.1:8767/mcp\n',
                    'http://127.0.0.1:8767/mcp?x=1','http://127.0.0.1:99999/mcp'):
            for func in (check_anonymous, run):
                with self.assertRaises(ValueError): func(bad)
        self.assertEqual(validate_loopback_url('http://127.0.0.1:8767/mcp'),'http://127.0.0.1:8767/mcp')

    def test_executable_not_path_fallback_and_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / ('uvx.exe' if os.name == 'nt' else 'uvx')
            exe.write_bytes(b'reviewed-fixture-not-executed')
            digest = hashlib.sha256(exe.read_bytes()).hexdigest()
            with patch.dict(os.environ, {'ORIGEN_UVX_PATH':str(exe),'ORIGEN_UVX_SHA256':digest}):
                self.assertEqual(trusted_uvx(),exe.resolve())
                exe.write_bytes(b'changed')
                with self.assertRaises(ValueError): trusted_uvx()
            with patch.dict(os.environ, {'ORIGEN_UVX_PATH':'uvx'}):
                with self.assertRaises(ValueError): trusted_uvx()

    def test_false_bearer_challenge(self):
        from urllib.error import HTTPError
        from email.message import Message
        headers = Message(); headers['WWW-Authenticate']='Basic realm="Bearer"'
        class Opener:
            def open(self, req, timeout): raise HTTPError(req.full_url,401,'Unauthorized',headers,None)
        with patch('security_probe.urllib.request.build_opener',return_value=Opener()):
            self.assertFalse(run()['negative_gate_passed'])


class AsyncAdversarialTests(unittest.IsolatedAsyncioTestCase):
    async def test_worker_valid_schema_with_ref(self):
        schema = {'type':'object','properties':{'id':{'$ref':'#/$defs/id'}},'$defs':{'id':{'type':'integer'}}}
        await validate_isolated(schema, {'id':1})
        await validate_isolated(schema)
        with self.assertRaises(ValueError): await validate_isolated(schema, {'id':'wrong'})

    async def test_worker_rejects_malformed_schema(self):
        with self.assertRaises(ValueError): await validate_isolated({'type':'invalid'})

    async def test_worker_timeout_and_event_loop_responsive(self):
        # Local synthetic regex stress case, no external network or service.
        schema = {'type':'object','properties':{'x':{'type':'string','pattern':'^(a+)+$'}}}
        ticks = 0
        async def heartbeat():
            nonlocal ticks
            for _ in range(12):
                await asyncio.sleep(.05); ticks += 1
        hb = asyncio.create_task(heartbeat())
        with self.assertRaises(ValueError): await validate_isolated(schema, {'x':'a'*100+'!'}, timeout=1.5)
        await hb
        self.assertEqual(ticks,12)

    async def test_worker_cancel_kills_child(self):
        original = asyncio.create_subprocess_exec
        started = asyncio.Event(); children = []
        async def spawn(*a,**kw):
            proc = await original(*a,**kw); children.append(proc); started.set(); return proc
        schema = {'type':'object','properties':{'x':{'pattern':'^(a+)+$'}}}
        with patch('security_core.asyncio.create_subprocess_exec',side_effect=spawn):
            task = asyncio.create_task(validate_isolated(schema,{'x':'a'*100+'!'}))
            await started.wait(); await asyncio.sleep(.05); task.cancel()
            with self.assertRaises(asyncio.CancelledError): await task
        self.assertIsNotNone(children[0].returncode)

    async def test_rate_limit_window_and_recovery(self):
        a=Admission(per_minute=2); lock=asyncio.Lock()
        with patch('security_core.time.monotonic',return_value=100):
            for _ in range(2):
                async with a.enter(lock): pass
            with self.assertRaises(BusyError):
                async with a.enter(lock): pass
        with patch('security_core.time.monotonic',return_value=161):
            async with a.enter(lock): pass
        self.assertEqual(a.pending,0)

    async def test_invalid_pagination_and_duplicate(self):
        for cursor in ('', 1, 'x'*4097):
            class Session:
                async def list_tools(self,cursor=None): return SimpleNamespace(tools=[],nextCursor=bad)
            bad=cursor
            with self.assertRaises(RuntimeError): await discover_tools(Session())
        class Dup:
            async def list_tools(self,cursor=None): return SimpleNamespace(tools=[SimpleNamespace(name='a')]*2,nextCursor=None)
        with self.assertRaises(RuntimeError): await discover_tools(Dup())

    async def test_total_timeout_cleanup(self):
        a=Admission(total_timeout=.02); lock=asyncio.Lock()
        with self.assertRaises(TimeoutError):
            async with a.enter(lock): await asyncio.sleep(1)
        self.assertFalse(lock.locked()); self.assertEqual(a.pending,0)

if __name__ == '__main__': unittest.main()
