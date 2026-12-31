"""Mock SDK adapter integration. No real Blender or OAuth execution."""
import asyncio
import importlib.util
import sys
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch, Mock, AsyncMock


def load_adapter():
    names = ['model_server','fastmcp','fastmcp.tools','mcp','mcp.client','mcp.client.stdio','mcp.types']
    modules = {n:ModuleType(n) for n in names}
    registrations = {}
    def register(**options):
        def decorate(func):
            registrations[func.__name__] = options
            return func
        return decorate
    modules['model_server'].mcp = SimpleNamespace(tool=register)
    modules['model_server'].require_owner = Mock()
    modules['model_server'].BLENDER_LOCK = asyncio.Lock()
    modules['fastmcp.tools'].ToolResult = lambda **kw: SimpleNamespace(**kw)
    modules['mcp'].ClientSession = Mock()
    modules['mcp'].StdioServerParameters = lambda **kw: SimpleNamespace(**kw)
    modules['mcp.client.stdio'].stdio_client = Mock()
    modules['mcp.types'].ToolAnnotations = lambda **kw: SimpleNamespace(**kw)
    modules['mcp.types'].TextContent = lambda **kw: SimpleNamespace(**kw)
    spec = importlib.util.spec_from_file_location('_origen_adapter_test',Path(__file__).with_name('professional_server.py'))
    adapter = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules): spec.loader.exec_module(adapter)
    return adapter, registrations


class AdapterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self): self.a, self.tools = load_adapter()

    async def test_four_tools_and_annotations(self):
        self.assertEqual(set(self.tools),{'origen_blender_inspection_schema','origen_blender_mesh_inspect','origen_blender_inspect_views','origen_blender_cc0_search'})
        for opts in self.tools.values():
            self.assertTrue(opts['annotations'].readOnlyHint)
            self.assertFalse(opts['annotations'].destructiveHint)

    async def test_unauthorized_never_connects(self):
        self.a.require_owner.side_effect = PermissionError('denied')
        with self.assertRaises(PermissionError): await self.a.upstream('look')
        self.a.stdio_client.assert_not_called()

    async def test_denied_tool_never_connects(self):
        with self.assertRaises(PermissionError): await self.a.upstream('execute_code')
        self.a.stdio_client.assert_not_called()

    async def test_owner_rechecked_before_spawn(self):
        self.a.require_owner.side_effect = [None,PermissionError('denied')]
        with self.assertRaises(PermissionError): await self.a.upstream('look')
        self.a.stdio_client.assert_not_called()
        self.assertEqual(self.a.ADMISSION.pending,0)

    async def test_success_and_error_contract(self):
        schema={'type':'object','properties':{'mode':{'type':'string','enum':['viewport']}}}
        item=SimpleNamespace(name='look',inputSchema=schema)
        result=SimpleNamespace(content=[{'type':'image','data':'fixture'}],structuredContent={'value':1},isError=False,model_dump_json=lambda:'{}')
        session=SimpleNamespace(initialize=AsyncMock(),list_tools=AsyncMock(return_value=SimpleNamespace(tools=[item],nextCursor=None)),call_tool=AsyncMock(return_value=result))
        @asynccontextmanager
        async def transport(*args,**kwargs):
            self.assertIn('errlog',kwargs); yield ('read','write')
        @asynccontextmanager
        async def client(*args): yield session
        with patch.object(self.a,'connection',return_value=object()),patch.object(self.a,'stdio_client',transport),patch.object(self.a,'ClientSession',client):
            actual=await self.a.upstream('look',{'mode':'viewport'})
            self.assertEqual(actual.content[:len(result.content)],result.content)
            self.assertEqual(actual.content[-1].text,'{"value":1}')
            self.assertEqual(actual.structured_content,result.structuredContent)
            session.call_tool.assert_awaited_once_with('look',arguments={'mode':'viewport'})
            session.call_tool.reset_mock()
            self.assertEqual((await self.a.upstream('look',schema_only=True))['input_schema'],schema)
            session.call_tool.assert_not_called()
            with self.assertRaises(RuntimeError): await self.a.upstream('look',{'mode':'camera'})
            session.call_tool.assert_not_called()
            session.call_tool.side_effect=RuntimeError('fixture-secret-never-display')
            with self.assertRaises(RuntimeError) as ctx: await self.a.upstream('look',{'mode':'viewport'})
            self.assertNotIn('fixture-secret',str(ctx.exception))
        self.assertEqual(self.a.ADMISSION.pending,0)

    async def test_owner_rechecked_after_schema_before_execution(self):
        self.a.require_owner.side_effect = [None, None, PermissionError('fixture-secret')]
        item=SimpleNamespace(name='look',inputSchema={'type':'object','properties':{}})
        session=SimpleNamespace(initialize=AsyncMock(),list_tools=AsyncMock(return_value=SimpleNamespace(tools=[item],nextCursor=None)),call_tool=AsyncMock())
        @asynccontextmanager
        async def transport(*args,**kwargs): yield ('read','write')
        @asynccontextmanager
        async def client(*args): yield session
        with patch.object(self.a,'connection',return_value=object()),patch.object(self.a,'stdio_client',transport),patch.object(self.a,'ClientSession',client):
            with self.assertRaises(PermissionError) as ctx: await self.a.upstream('look')
            self.assertNotIn('fixture-secret',str(ctx.exception))
            session.call_tool.assert_not_called()
        self.assertEqual(self.a.ADMISSION.pending,0)

    async def test_owner_rechecked_before_output(self):
        self.a.require_owner.side_effect = [None, None, None, PermissionError('fixture-secret')]
        schema={'type':'object','properties':{}}
        item=SimpleNamespace(name='look',inputSchema=schema)
        result=SimpleNamespace(content=[],structuredContent={'secret':'fixture-secret'},isError=False,model_dump_json=lambda:'{}')
        session=SimpleNamespace(initialize=AsyncMock(),list_tools=AsyncMock(return_value=SimpleNamespace(tools=[item],nextCursor=None)),call_tool=AsyncMock(return_value=result))
        @asynccontextmanager
        async def transport(*args,**kwargs): yield ('read','write')
        @asynccontextmanager
        async def client(*args): yield session
        with patch.object(self.a,'connection',return_value=object()),patch.object(self.a,'stdio_client',transport),patch.object(self.a,'ClientSession',client):
            with self.assertRaises(PermissionError) as ctx: await self.a.upstream('look')
            self.assertNotIn('fixture-secret',str(ctx.exception))
            session.call_tool.assert_awaited_once()
        self.assertEqual(self.a.ADMISSION.pending,0)

    async def test_view_contract(self):
        with patch.object(self.a,'upstream',new_callable=AsyncMock) as call:
            await self.a.origen_blender_inspect_views()
            self.assertEqual(len(call.call_args.args[1]['views']),6)
            with self.assertRaises(ValueError): await self.a.origen_blender_inspect_views(distance=float('nan'))
            with self.assertRaises(ValueError): await self.a.origen_blender_inspect_views(views=['front','front'])

    async def test_search_stays_polyhaven(self):
        with patch.object(self.a,'upstream',new_callable=AsyncMock) as call:
            await self.a.origen_blender_cc0_search('stone',limit=100)
            self.assertEqual(call.call_args.args,('search_assets',{'source':'polyhaven','query':'stone','asset_type':'all','limit':20}))

if __name__=='__main__': unittest.main()
