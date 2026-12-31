"""Exercise real npm, venv and pip on two synthetic local MCP packages. No Internet.
Only the test copy of github64.mjs is pointed at the loopback package registry.
The production URL and lock validation rules have separate unit tests.
"""
from pathlib import Path
import os,tempfile,tarfile,zipfile,sys,subprocess,base64,io,hashlib,json,http.server,threading
root=Path(__file__).resolve().parents[1]
core=root/'Origen_V64/Core'
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp)
    src=base/'test.mjs'
    wheel='length_mcp-1.0.0-py3-none-any.whl'
    dist='length_mcp-1.0.0.dist-info/'
    pyapp="""import json,sys
def main():
 for line in sys.stdin:
  m=json.loads(line)
  if 'id' not in m: continue
  if m['method']=='initialize': result=dict(protocolVersion=m['params']['protocolVersion'],capabilities=dict(tools={}),serverInfo=dict(name='length',version='1'))
  elif m['method']=='tools/list': result=dict(tools=[dict(name='length',description='Length example',inputSchema=dict(type='object',properties={}))])
  else: result=dict(content=[dict(type='text',text='ok')])
  print(json.dumps(dict(jsonrpc='2.0',id=m['id'],result=result)),flush=True)
"""
    contents={'length_app.py':pyapp,dist+'WHEEL':'Wheel-Version: 1.0\nGenerator: OrigenTest\nRoot-Is-Purelib: true\nTag: py3-none-any\n',dist+'METADATA':'Metadata-Version: 2.1\nName: length-mcp\nVersion: 1.0.0\n',dist+'entry_points.txt':'[console_scripts]\nlength=length_app:main\n'}
    with zipfile.ZipFile(base/wheel,'w') as z:
        for name,value in contents.items():z.writestr(name,value)
        z.writestr(dist+'RECORD',''.join(f'{k},,\n' for k in [*contents,dist+'RECORD']))
    package={'name':'length-mcp','version':'1.0.0','bin':{'length':'index.mjs'}}
    npm=base/'package.tgz'
    with tarfile.open(npm,mode='w:gz') as tf:
        for name,data in [('package.json',json.dumps(package).encode()),('index.mjs',(root/'tests/hub-server.mjs').read_bytes())]:
            info=tarfile.TarInfo('package/'+name);info.size=len(data);tf.addfile(info,io.BytesIO(data))
    sri='sha512-'+base64.b64encode(hashlib.sha512(npm.read_bytes()).digest()).decode()
    class Registry(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path=='/length-mcp':
                data=json.dumps({'name':'length-mcp','dist-tags':{'latest':'1.0.0'},'versions':{'1.0.0':{**package,'dist':{'tarball':url+'package.tgz','integrity':sri}}}}).encode()
            elif self.path=='/package.tgz':data=npm.read_bytes()
            elif self.path=='/'+wheel:data=(base/wheel).read_bytes()
            else:return self.send_error(404)
            self.send_response(200);self.send_header('Content-Length',str(len(data)))
            self.send_header('Content-Type','application/json' if self.path=='/length-mcp' else 'application/octet-stream')
            self.end_headers();self.wfile.write(data)
        def log_message(self,*a):pass
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Registry)
    url='http://127.0.0.1:'+str(server.server_port)+'/'
    threading.Thread(target=server.serve_forever,daemon=True).start()
    installer=(core/'github64.mjs').read_text().replace('./desktop-privacy.mjs',(core/'desktop-privacy.mjs').as_uri())
    installer=installer.replace('--registry=https://registry.npmjs.org/','--registry='+url).replace(r'https:\/\/registry\.npmjs\.org\/', r'http:\/\/127\.0\.0\.1:'+str(server.server_port)+r'\/').replace('https://pypi.org/simple/',url+'simple/')
    (base/'installer.mjs').write_text(installer)
    reviews=[{'info':{'format':'npm','alias':'gh-node','name':'length-mcp','entry':'index.mjs','version':'1.0.0','integrity':sri}},
       {'info':{'format':'PyPI','alias':'gh-python','name':'length-mcp','version':'1.0.0','entry':'length_app:main','command':'length','sha256':hashlib.sha256((base/wheel).read_bytes()).hexdigest()},'url':url+wheel,'python':sys.executable}]
    src.write_text("""import {stageRepository} from './installer.mjs';
import {discoverHub,treeDigest} from 'HUB';
import assert from 'node:assert/strict';
for(const review of REVIEWS){
 const def=await stageRepository(process.cwd(),review,AbortSignal.timeout(90000));
 const before=await treeDigest(def.cwd);
 const scan=await discoverHub(def);
 assert.equal(scan.tools.length,review.info.format==='npm'?1000:1);
 assert.equal(await treeDigest(def.cwd),before);
 console.log('PASS',review.info.format,'installed, pinned and discovered',scan.tools.length,'tools');
}
""".replace('HUB',(core/'hub64.mjs').as_uri()).replace('REVIEWS',json.dumps(reviews)))
    try:subprocess.run(['node',str(src)],check=True,cwd=base,env={'HOME':tmp,'PATH':os.environ['PATH'],'LANG':'C.UTF-8'},timeout=160)
    finally:server.shutdown();server.server_close()
