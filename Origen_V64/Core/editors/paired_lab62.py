"""Finite loopback MCP fixture for paired_lab62.mjs. Runs on Blender's main thread.
Only the disposable factory scene, one fixed primitive and one exact location per process.
No opening assets, external requests, arbitrary code, output files or saving.
"""
import importlib.util
import json
import os
import re
import secrets
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import bpy

if not (bpy.app.background and not bpy.data.filepath and '--factory-startup' in sys.argv and
        '--disable-autoexec' in sys.argv and os.environ.get('ORIGEN_LAB62') in ('A','B')):
    raise RuntimeError('Use the isolated Node test launcher')
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('local_adapter',Path(__file__).with_name('blender61.py'))
adapter=importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='Scratch'+os.environ['ORIGEN_LAB62']
x=250 if scene.name=='ScratchA' else 750
instance=secrets.token_hex(16)
target={'project':scene.name,'instance':instance}
empty=dict(type='object',properties={},additionalProperties=False)
tools=[dict(name='get_editor_status',description='Count disposable objects.',inputSchema=empty,
            annotations=dict(readOnlyHint=True,destructiveHint=False)),
       dict(name='place_lab_box',description='Create the one permitted lab box and measure it.',
            inputSchema=dict(type='object',properties={'x_mm':dict(type='integer',const=x)},
                             required=['x_mm'],additionalProperties=False),
            _meta={'origen/target':target})]
used=False


def call(params):
    global used
    if params.get('name')=='get_editor_status' and params.get('arguments')=={}:
        result={'objects':len(scene.objects)}
    else:
        # Recheck local project identity immediately before the bounded mutation.
        if (used or params.get('name')!='place_lab_box' or params.get('arguments')!={'x_mm':x}
                or params.get('_meta',{}).get('origen/target')!=target
                or bpy.context.scene!=scene or bpy.data.filepath or scene.name!=target['project']
                or len(scene.objects)!=0):
            raise ValueError()
        used=True
        result=adapter.run(bpy.context,dict(engine='blender',steps=[
            dict(op='box',id='Sample',position_mm=[x,0,500]),
            dict(op='inspect',id='Sample')]))
        if len(scene.objects)!=1 or result['x_mm']!=x:
            raise ValueError()
    return dict(content=[dict(type='text',text='Synthetic Blender lab')],structuredContent=result)


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def send_data(self,status,payload=None):
        body=json.dumps(payload).encode() if payload is not None else b''
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        try:
            if (self.path!='/mcp' or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}'
                    or 'Origin' in self.headers or 'Transfer-Encoding' in self.headers or
                    self.headers.get_content_type()!='application/json'):
                return self.send_data(403)
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=8192:
                return self.send_data(413)
            m=json.loads(self.rfile.read(n))
            if m.get('jsonrpc')!='2.0':
                return self.send_data(400)
            method=m['method']
            if method=='notifications/initialized' and 'id' not in m:
                return self.send_data(202)
            if type(m.get('id')) is not int:
                return self.send_data(400)
            if method=='initialize':
                result=dict(protocolVersion='2025-11-25',capabilities={'tools':{}},
                            serverInfo=dict(name='origen-disposable-blender',version=bpy.app.version_string))
            elif method=='tools/list':
                result=dict(tools=tools)
            elif method=='tools/call':
                result=call(m['params'])
            else:
                return self.send_data(400)
            self.send_data(200,dict(jsonrpc='2.0',id=m['id'],result=result))
        except Exception:
            self.send_data(400)


class Bounded(HTTPServer):
    def get_request(self):
        conn,addr=super().get_request()
        conn.settimeout(2)
        return conn,addr


with Bounded(('127.0.0.1',0),Handler) as server:
    print('LAB62',server.server_port,flush=True)
    server.timeout=.5
    until=time.monotonic()+60
    for _ in range(160):
        if time.monotonic()>=until:
            break
        server.handle_request()
