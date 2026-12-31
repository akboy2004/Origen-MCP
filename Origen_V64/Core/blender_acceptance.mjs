// End-to-end local fixture, with a real Blender process, simulated host approvals, no project loaded.
import {Gateway} from './origen-mcp/src/gateway.mjs';
import {inspectPng} from './origen-mcp/src/visual.mjs';
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {createInterface} from 'node:readline';
import path from 'node:path';
import os from 'node:os';
import assert from 'node:assert/strict';
const entry=fileURLToPath(import.meta.url);
const worker=fileURLToPath(new URL('./editors/blender_wire_fixture.py',import.meta.url));
const [mode,exe,digest]=process.argv.slice(2);
assert.equal(process.argv.length,5);
async function verify(){
 assert.ok(path.isAbsolute(exe)&&/^(blender|blender\.exe)$/i.test(path.basename(exe))&&
  (process.platform!=='win32'||/^[a-z]:[\\/]/i.test(exe))&&(await fs.realpath(exe))===exe);
 const hash=createHash('sha256');for await(const chunk of createReadStream(exe))hash.update(chunk);
 assert.equal(hash.digest('hex'),digest);
}
if(mode==='--fixture'){
 await verify();
 const scratch=process.cwd();
 assert.ok(path.basename(scratch).startsWith('origen-bpy-')&&!(await fs.readdir(scratch)).length);
 {
  const proc=spawn(exe,['-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','--python',worker,'--','--origen-v55-test'],
    {cwd:scratch,stdio:['pipe','pipe','ignore'],shell:false});
  const finished=new Promise((resolve,reject)=>{proc.once('error',reject);proc.once('close',resolve);});
  const done=()=>{proc.stdin.end();};
  process.once('SIGTERM',done);
  process.stdin.pipe(proc.stdin);
  proc.stdin.on('error',()=>{});
  for await(const line of createInterface({input:proc.stdout})){
   if(line.startsWith('ORIGEN_TEST '))process.stdout.write(line.slice(12)+'\n');
  }
  if(await finished)process.exitCode=2;
 }
}else{
 assert.equal(mode,'--check','Use node blender_acceptance.mjs --check ABSOLUTE_BLENDER_PATH REVIEWED_SHA256');
 await verify();
 const scratch=await fs.mkdtemp(path.join(os.tmpdir(),'origen-bpy-'));
 const server={cwd:scratch,id:'blender',enabled:true,transport:'stdio',command:process.execPath,args:[entry,'--fixture',exe,digest],
  limits:{discoveryTimeoutMs:15000,callTimeoutMs:90000},tools:{capture:'read',change:'approve',restore:'approve'},pins:{}};
 const g=new Gateway({servers:[server]});
 try{
  await g.discover();
  assert.equal(g.status()[0].status,'connected');
  const routes=g.status()[0].tools;
  assert.deepEqual(routes.map(t=>t.upstream),['capture','change','restore']);
  for(const t of routes)server.pins[t.upstream]=t.fingerprint;
  await g.discover();
  const seen=[];
  g.approvals.request=async (name,args)=>{
   seen.push(name);return ['blender/change','blender/restore'].includes(name)&&Object.keys(args).length===0;
  };
  const frames=[];
  for(const t of routes){
   const r=await g.call(t.name,{});
   assert.ok(!r.isError);
   assert.equal(r.content[0].type,'image');
   assert.deepEqual(inspectPng(Buffer.from(r.content[0].data,'base64')),{width:256,height:256});
   frames.push(r.structuredContent);
  }
  assert.deepEqual(frames[0],frames[2]);
  assert.notEqual(frames[0].pixel_sha256,frames[1].pixel_sha256);
  assert.deepEqual(frames[1].position_mm,[380,0,500]);
  assert.deepEqual(seen,['blender/change','blender/restore']);
  console.log(JSON.stringify({real_blender:true,frames,restored:true,simulated_approvals:seen,live_editor:false}));
 }finally{g.close();await fs.rm(scratch,{recursive:true,force:true,maxRetries:4,retryDelay:200});}
}
