import asyncio, json, subprocess, sys, unittest
from pathlib import Path
from unittest.mock import patch
from importlib.metadata import PackageNotFoundError
from host_sdk_smoke import check_session, run, report
from sdk_smoke_fixture import dispatch, CONTENT, STRUCT, URI, VERSION

class Result:
    def __init__(self,data): self.data=data
    def model_dump(self,**kwargs): return self.data

class Session:
    async def initialize(self): return self.request('initialize')
    async def list_tools(self): return self.request('tools/list')
    async def call_tool(self,name,arguments): return self.request('tools/call',name=name,arguments=arguments)
    async def list_resources(self): return self.request('resources/list')
    async def read_resource(self,uri): return self.request('resources/read',uri=uri)
    async def list_prompts(self): return self.request('prompts/list')
    async def get_prompt(self,name,arguments): return self.request('prompts/get',name=name,arguments=arguments)
    def request(self,method,**params): return Result(dispatch({'id':1,'method':method,'params':params})['result'])

class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_all_checks(self):
        checks=await check_session(Session(),str); self.assertEqual(len(checks),10); self.assertTrue(all(checks.values()))
    async def test_missing_sdk(self):
        with patch('host_sdk_smoke.md.version',side_effect=PackageNotFoundError): self.assertEqual((await run())['status'],'sdk_not_installed')
    async def test_unreviewed_sdk(self):
        with patch('host_sdk_smoke.md.version',return_value='2.0.0'): self.assertEqual((await run())['status'],'sdk_family_not_reviewed')
    async def test_lost_image_detected(self):
        class Bad(Session):
            async def call_tool(self,*a,**kw): return Result({'content':CONTENT[:1],'structuredContent':STRUCT,'isError':False})
        c=await check_session(Bad(),str); self.assertFalse(c['native_content_order_values']); self.assertTrue(c['native_structured_json'])
    async def test_json_mismatch_detected(self):
        class Bad(Session):
            async def call_tool(self,*a,**kw): return Result({'content':CONTENT,'structuredContent':{},'isError':False})
        self.assertFalse((await check_session(Bad(),str))['native_structured_json'])
    def test_real_fixture_subprocess(self):
        calls=[{'id':1,'method':'initialize'},{'method':'notifications/initialized'},{'id':2,'method':'tools/list'},{'id':3,'method':'tools/call','params':{'name':'fixture'}},{'id':4,'method':'resources/read','params':{'uri':URI}},{'id':5,'method':'prompts/get','params':{'name':'fixture'}},{'id':6,'method':'unknown'}]
        payload=''.join(json.dumps({'jsonrpc':'2.0',**c})+'\n' for c in calls).encode()
        p=subprocess.run([sys.executable,'-I',str(Path(__file__).with_name('sdk_smoke_fixture.py'))],input=payload,capture_output=True,timeout=5,check=True)
        r=[json.loads(line) for line in p.stdout.splitlines()]; self.assertEqual([x['id'] for x in r],[1,2,3,4,5,6]); self.assertEqual(r[0]['result']['protocolVersion'],VERSION); self.assertEqual(r[2]['result']['content'],CONTENT); self.assertEqual(r[2]['result']['structuredContent'],STRUCT); self.assertEqual(r[-1]['error']['code'],-32601); self.assertEqual(p.stderr,b'')
    def test_no_approval(self): self.assertFalse(report('passed')['public_release_approved'])

if __name__=='__main__': unittest.main()
