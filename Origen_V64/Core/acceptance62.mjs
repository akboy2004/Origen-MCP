// Real local studio session using the installed stdio command and a trusted Blender process.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {localOBJ} from './obj56.mjs';
import {Queue,sha} from './queue56.mjs';
import {Stdio,PROTOCOLS} from './origen-mcp/src/rpc.mjs';
import {locations,configure,disconnect} from './install61.mjs';
import {claim,blender,release} from './review56.mjs';
const [exe,pin,save,fileOBJ]=process.argv.slice(2);
assert.ok(exe&&pin,'Pass a reviewed absolute Blender path and SHA256.');
const dir=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'Origen acceptance '));
const site=locations(dir),home=path.join(dir,'codex');
const file=path.join(home,'config.toml');
let client,q;
async function launch(){
 const args=JSON.parse((await fs.readFile(file,'utf8')).split('args = ')[1].split('\n')[0]);
 const c=new Stdio({command:process.execPath,args},()=>{});
 await c.request('initialize',{protocolVersion:PROTOCOLS[0],capabilities:{},clientInfo:{name:'v60-test',version:'1'}},15000);
 c.notify('notifications/initialized');
 assert.equal((await c.request('tools/list',{},10000)).tools.length,23);
 return c;
}
const call=(suffix,args)=>client.request('tools/call',{name:'origen_preview_'+suffix,arguments:args},10000);
try{
 await fs.mkdir(home,{mode:0o700});
 const old='# isolated settings\n[mcp_servers.keep]\ncommand = "keep"\n';
 await fs.writeFile(file,old,{mode:0o600});
 assert.ok((await configure(site,home)).created);
 client=await launch();
 const mesh=fileOBJ?{...await localOBJ(fileOBJ),file:fileOBJ}:null;
 const plan={engine:'blender',shape:mesh?'local_mesh':'sphere',color:mesh?'de7636':'377eae',size_mm:800};
 const created=(await call('request',plan)).structuredContent;
 const auth={ticket:created.ticket};
 assert.equal(created.state,'pending');
 assert.ok((await call('collect',auth)).isError);
 client.close();client=await launch();
 assert.equal((await call('status',auth)).structuredContent.state,'pending');
 q=new Queue(site.queue);
 const row=await claim(q,site,q.list()[0]);
 if(mesh){
  assert.ok(!JSON.stringify(created).includes(fileOBJ));
  await assert.rejects(blender(q,site,row,exe,pin,{...mesh,sourcePin:'a'.repeat(64)}));
 }
 const reviewed=await blender(q,site,row,exe,pin,mesh);
 assert.ok((await call('collect',auth)).isError);
 await release(q,site,reviewed,reviewed.imageSha256);
 const response=await call('collect',auth);
 const png=Buffer.from(response.content[1].data,'base64');
 assert.equal(sha(png),reviewed.imageSha256);
 if(save){
  assert.ok(path.isAbsolute(save)&&save.endsWith('.png'));
  await fs.writeFile(save,png,{flag:'wx',mode:0o600});
 }
 assert.ok(!png.includes(Buffer.from(dir)));
 assert.ok((await call('collect',auth)).isError);
 assert.equal(q.list()[0].state,'collected');
 assert.ok((await fs.stat(path.join(site.queue,'job-'+row.id,'preview.blend'))).size>0);
 q.close();q=null;client.close();client=null;
 const removed=await disconnect(site,home,true);
 assert.ok(removed.retained);
 assert.equal(await fs.readFile(file,'utf8'),old);
 console.log(JSON.stringify({setup:true,tools:23,shape:plan.shape,...(mesh?{vertices:mesh.vertices,faces:mesh.faces,changedMeshRefused:true}:{}),restarted:true,rendered:true,realBlender:true,operatorApprovals:'simulated',bytes:png.length,
  sha256:sha(png),refusedBeforeRelease:true,replayDenied:true,originalConfigRestored:true,retired:true}));
}finally{client?.close();q?.close();await fs.rm(dir,{recursive:true,force:true,maxRetries:5,retryDelay:100});}
