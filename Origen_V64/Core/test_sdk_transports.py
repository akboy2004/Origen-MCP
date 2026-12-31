import hashlib, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from sdk_transports import HttpConnector,StdioConnector,guarded_http_factory,origin,_sdk_version

class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_origin_restrictions(self):
        for url in ['http://example.com/mcp','file:///tmp/a','https://user:pw@example.com/mcp','https://example.com/#frag','https://example.com\\@evil.test','https://example.com:99999','http://localhost/mcp']:
            with self.subTest(url=url),self.assertRaises(ValueError): origin(url)
        self.assertEqual(origin('https://EXAMPLE.com/mcp'),('https','example.com',443))
        self.assertEqual(origin('http://127.0.0.1:8767/mcp'),('http','127.0.0.1',8767))
    async def test_header_validation(self):
        for headers in [(('Host','evil.test'),),(('Authorization','a'),('authorization','b')),(('X-Test','a\r\nb'),)]:
            with self.assertRaises(ValueError): HttpConnector('https://example.com/mcp',headers=headers)
        with self.assertRaises(ValueError): HttpConnector('http://127.0.0.1/mcp',headers=(('Authorization','Bearer dummy'),))
        self.assertNotIn('dummy',repr(HttpConnector('https://example.com/mcp',headers=(('Authorization','Bearer dummy'),))))
    async def test_http_guard(self):
        import httpx
        async with guarded_http_factory('https://example.com/mcp')() as client:
            self.assertFalse(client.follow_redirects); self.assertFalse(client.trust_env)
            check=client.event_hooks['request'][0]
            await check(httpx.Request('POST','https://example.com/messages'))
            for url in ['https://other.test/mcp','https://example.com:8443/mcp','http://127.0.0.1/mcp']:
                with self.assertRaises((RuntimeError,ValueError)): await check(httpx.Request('POST',url))
            response=client.event_hooks['response'][0]
            await response(httpx.Response(200))
            with self.assertRaises(RuntimeError): await response(httpx.Response(307,headers={'location':'https://other.test'}))
    async def test_executable_hash_and_absolute_path(self):
        with self.assertRaises(ValueError): StdioConnector('python')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'local.exe'; p.write_bytes(b'fixture')
            c=StdioConnector(str(p),sha256=hashlib.sha256(b'fixture').hexdigest())
            self.assertEqual(c.executable(),str(p.resolve()))
            p.write_bytes(b'changed')
            with self.assertRaises(ValueError): c.executable()
    async def test_sdk_version_gate(self):
        for v in ('1.29.9','2.2.0','1.30.0rc1'):
            with patch('sdk_transports.version',return_value=v),self.assertRaises(RuntimeError): _sdk_version()
        with patch('sdk_transports.version',return_value='1.30.0'): self.assertEqual(_sdk_version(),'1.30.0')
    async def test_connector_dispatch_mock_sdk(self):
        import sys
        from contextlib import asynccontextmanager
        from types import SimpleNamespace
        seen=[]
        @asynccontextmanager
        async def stream(*args,**kw):
            seen.append((args,kw)); yield ('read','write',None)
        class Session:
            def __init__(self,*args): self.args=args
            async def __aenter__(self): return self
            async def __aexit__(self,*args): pass
            async def initialize(self): seen.append('initialized')
        modules={'mcp':SimpleNamespace(ClientSession=Session,StdioServerParameters=lambda **kw:kw),
                 'mcp.client.streamable_http':SimpleNamespace(streamablehttp_client=stream),
                 'mcp.client.sse':SimpleNamespace(sse_client=stream)}
        with patch.dict(sys.modules,modules),patch('sdk_transports._sdk_version',return_value='1.30.0'):
            for kind in ['streamable-http','sse']:
                async with HttpConnector('https://example.com/mcp',kind)() as session:
                    self.assertEqual(session.args,('read','write'))
        self.assertEqual(seen.count('initialized'),2)
        self.assertTrue(callable(seen[0][1]['httpx_client_factory']))
