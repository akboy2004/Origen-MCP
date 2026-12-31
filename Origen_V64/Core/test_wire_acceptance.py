"""Local wire acceptance fixtures. Not official SDK conformance tests."""
import asyncio, base64, hashlib, json, os, sys, tempfile, threading, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import contextmanager
from mcp_manager import approve, preview
from sdk_transports import guarded_http_factory

FIXTURE = r'''
import base64,json,sys

def receive():
    return json.loads(sys.stdin.buffer.readline())
def send(msg):
    sys.stdout.buffer.write(json.dumps(msg,ensure_ascii=False,separators=(',',':')).encode()+b'\n'); sys.stdout.buffer.flush()
def respond(i,result): send({'jsonrpc':'2.0','id':i,'result':result})
r=receive(); assert r['method']=='initialize'
respond(r['id'],{'protocolVersion':r['params']['protocolVersion'],'capabilities':{'tools':{},'resources':{'subscribe':True},'prompts':{}},'serverInfo':{'name':'wire-fixture','version':'1'}})
assert receive()['method']=='notifications/initialized'
r=receive(); assert r['method']=='tools/call'
send({'jsonrpc':'2.0','id':'sample-1','method':'sampling/createMessage','params':{'messages':[{'role':'user','content':{'type':'text','text':'fixture'}}],'maxTokens':8}})
assert receive()['result']['content']['text']=='fixture reply'
send({'jsonrpc':'2.0','id':'elicit-1','method':'elicitation/create','params':{'message':'fixture','requestedSchema':{'type':'object','properties':{'ok':{'type':'boolean'}}}}})
assert receive()['result']['content']=={'ok':True}
send({'jsonrpc':'2.0','method':'notifications/progress','params':{'progressToken':'p1','progress':1,'total':2}})
respond(r['id'],{'content':[{'type':'text','text':'नमस्ते — native'},{'type':'image','mimeType':'image/png','data':base64.b64encode(b'fixture-image-1').decode()},{'type':'image','mimeType':'image/png','data':base64.b64encode(b'fixture-image-2').decode()}],'structuredContent':{'nested':[1,{'ok':True}],'message':'native'},'isError':False})
r=receive(); assert r['method']=='resources/subscribe'; respond(r['id'],{})
send({'jsonrpc':'2.0','method':'notifications/resources/updated','params':{'uri':'fixture://resource'}})
r=receive(); assert r['method']=='tools/call'
assert receive()['method']=='notifications/cancelled'
send({'jsonrpc':'2.0','id':r['id'],'error':{'code':-32800,'message':'fixture cancelled'}})
r=receive(); assert r['method']=='vendor/future_extension'; respond(r['id'],{'received':r['params']})
'''

class NativeWire(unittest.IsolatedAsyncioTestCase):
    async def test_bidirectional_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); cfg=p/'config.json'; pol=p/'policy.json'; state=p/'state'; fixture=p/'fixture.py'
            fixture.write_text(FIXTURE,encoding='utf-8')
            cfg.write_text(json.dumps({'mcpServers':{'fixture':{'command':sys.executable,'args':[str(fixture)]}}}))
            pol.write_text(json.dumps({'servers':{'fixture':{k:True for k in ['all_tools','all_resources','all_templates','all_prompts']}}}))
            approve(cfg,pol,state,preview(cfg).digest)
            proc=await asyncio.create_subprocess_exec(sys.executable,str(Path(__file__).with_name('native_local_stdio.py')),'--config',str(cfg),'--state',str(state),'--server','fixture','--full-local-trust',stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
            async def send(msg):
                proc.stdin.write((json.dumps({'jsonrpc':'2.0',**msg},ensure_ascii=False)+'\n').encode()); await proc.stdin.drain()
            async def recv():
                line=await asyncio.wait_for(proc.stdout.readline(),timeout=8)
                self.assertTrue(line,'unexpected end of subprocess output'); return json.loads(line)
            try:
                await send({'id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{'sampling':{},'elicitation':{}},'clientInfo':{'name':'fixture-client','version':'1'}}})
                self.assertEqual((await recv())['result']['protocolVersion'],'2025-11-25')
                await send({'method':'notifications/initialized'})
                await send({'id':2,'method':'tools/call','params':{'name':'fixture','arguments':{},'_meta':{'progressToken':'p1'}}})
                r=await recv(); self.assertEqual(r['method'],'sampling/createMessage')
                await send({'id':r['id'],'result':{'role':'assistant','model':'fixture','content':{'type':'text','text':'fixture reply'}}})
                r=await recv(); self.assertEqual(r['method'],'elicitation/create')
                await send({'id':r['id'],'result':{'action':'accept','content':{'ok':True}}})
                self.assertEqual((await recv())['params']['progressToken'],'p1')
                r=(await recv())['result']; self.assertEqual(r['content'][0]['text'],'नमस्ते — native'); self.assertEqual(r['structuredContent'],{'nested':[1,{'ok':True}],'message':'native'}); self.assertFalse(r['isError'])
                self.assertEqual([hashlib.sha256(base64.b64decode(x['data'])).hexdigest() for x in r['content'][1:]],[hashlib.sha256(x).hexdigest() for x in (b'fixture-image-1',b'fixture-image-2')])
                await send({'id':3,'method':'resources/subscribe','params':{'uri':'fixture://resource'}}); self.assertEqual((await recv())['id'],3); self.assertEqual((await recv())['method'],'notifications/resources/updated')
                await send({'id':4,'method':'tools/call','params':{'name':'fixture','arguments':{}}}); await send({'method':'notifications/cancelled','params':{'requestId':4}}); self.assertEqual((await recv())['error']['code'],-32800)
                await send({'id':5,'method':'vendor/future_extension','params':{'extension':[1,2]}}); self.assertEqual((await recv())['result'],{'received':{'extension':[1,2]}})
                proc.stdin.close(); await proc.stdin.wait_closed(); self.assertEqual(await asyncio.wait_for(proc.wait(),8),0); self.assertEqual(await proc.stderr.read(),b'')
            finally:
                if proc.returncode is None:
                    proc.kill(); await proc.wait()

@contextmanager
def endpoint(redirect=None):
    seen=[]
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body=self.rfile.read(int(self.headers.get('Content-Length','0'))); seen.append((self.path,body))
            if redirect:
                self.send_response(307); self.send_header('Location',redirect)
            else:
                self.send_response(200); self.send_header('Content-Type','application/json')
            self.end_headers()
            if not redirect: self.wfile.write(body)
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
    try: yield f'http://127.0.0.1:{server.server_port}/mcp',seen
    finally: server.shutdown(); server.server_close(); t.join()

class HttpWire(unittest.IsolatedAsyncioTestCase):
    async def test_native_body_same_origin(self):
        with endpoint() as (url,seen):
            raw=b'{"jsonrpc":"2.0","id":7,"method":"tools/list"}'
            async with guarded_http_factory(url)() as client:
                result=await client.post(url,content=raw); self.assertEqual(result.content,raw)
            self.assertEqual(seen,[('/mcp',raw)])
    async def test_redirect_never_reaches_other_origin(self):
        with endpoint() as (destination,received),endpoint(destination) as (source,seen):
            async with guarded_http_factory(source)() as client:
                with self.assertRaises(RuntimeError): await client.post(source,content=b'fixture-not-a-secret')
                with self.assertRaises(RuntimeError): await client.post(destination,content=b'fixture-not-a-secret')
            self.assertEqual(len(seen),1); self.assertEqual(received,[])

if __name__=='__main__': unittest.main()
