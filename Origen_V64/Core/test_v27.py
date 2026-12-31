import unittest
from types import SimpleNamespace
from unittest.mock import patch
from sdk_v2_candidate import V2Session,check_version,hooks
from apps_resource_bridge import read_app,app_uri,MIME,RouteDenied,RouteFailure
class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_version(self):
        for v in ('1.32.0','2.0.0a1','3.0.0'):
            with patch('sdk_v2_candidate.version',return_value=v),self.assertRaises(RuntimeError):check_version()
        with patch('sdk_v2_candidate.version',return_value='2.0.0'):self.assertEqual(check_version(),'2.0.0')
    async def test_hooks(self):
        h=hooks('https://a.example/mcp');await h['request'][0](SimpleNamespace(url='https://a.example/mcp'))
        with self.assertRaises(RuntimeError):await h['request'][0](SimpleNamespace(url='https://b.example/mcp'))
        with self.assertRaises(RuntimeError):await h['response'][0](SimpleNamespace(status_code=307))
    async def test_native(self):
        item={'content':[{'type':'text','text':'original'}], '_meta':{'test':'yes'}}
        class C:
            async def list_tools(self,**kw):self.kw=kw;return item
            async def read_resource(self,*a,**kw):return item
        c=C();s=V2Session(c);self.assertIs(await s.list_tools('next'),item);self.assertEqual(c.kw,{'cursor':'next','cache_mode':'bypass'});self.assertIs(await s.read_resource('ui://a'),item)
    async def test_app(self):
        data={'contents':[{'uri':'ui://app/view','mimeType':MIME,'text':'<html>test</html>','_meta':{'ui':{'csp':{}}}}]}
        class R:
            async def dispatch(self,verify,method,p):
                if method=='tools/list':return [{'name':'tool','_meta':{'ui':{'resourceUri':'ui://app/view'}}}]
                self.p=p;return data
        r=R();self.assertIs(await read_app(r,None,'a','tool',negotiated_mime_types={MIME}),data);self.assertEqual(r.p['uri'],'ui://app/view')
        with self.assertRaises(RouteDenied):await read_app(r,None,'a','tool',negotiated_mime_types=set())
        with self.assertRaises(RouteDenied):await read_app(r,None,'a','other',negotiated_mime_types={MIME})
    async def test_bad_uri(self):
        for uri in ('https://a','file:///tmp/a','ui://a\n'):
            with self.assertRaises(RouteFailure):app_uri({'_meta':{'ui':{'resourceUri':uri}}})
        with self.assertRaises(RouteFailure):app_uri({'_meta':{'ui':{'resourceUri':'ui://a'},'ui/resourceUri':'ui://b'}})
