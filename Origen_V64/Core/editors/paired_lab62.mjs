// Synthetic approval harness. Only use the trusted Blender binary on this host.
import {Studio} from '../studio61.mjs';
import {inventory,dispatch} from '../routes61.mjs';
import {discover,options} from '../pair.mjs';
import {Gateway} from '../origen-mcp/src/gateway.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {createInterface} from 'node:readline';
import {once} from 'node:events';
const root=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'origen-62-native-'));
const children=[];
let q,g;
async function launch(letter){
 const home=path.join(root,letter);
 await fs.mkdir(home,{mode:0o700});
 const env={HOME:home,APPDATA:home,LOCALAPPDATA:home,USERPROFILE:home,BLENDER_USER_RESOURCES:home,
  TMPDIR:home,TMP:home,TEMP:home,ORIGEN_LAB62:letter,PYTHONDONTWRITEBYTECODE:'1'};
 for(const key of ['PATH','SystemRoot','WINDIR','LANG'])if(process.env[key])env[key]=process.env[key];
 const child=spawn(process.argv[2]||'blender',['-b','--factory-startup','--disable-autoexec','-t','1',
  '--python-exit-code','1','--python',fileURLToPath(new URL('paired_lab62.py',import.meta.url))],
  {cwd:home,env,stdio:['ignore','pipe','inherit'],timeout:75000});
 children.push(child);
 const lines=createInterface({input:child.stdout});
 for await(const line of lines){
  const found=/^LAB62 ([0-9]+)$/.exec(line);
  if(found)return found[1];
 }
 throw Error('Disposable Blender failed to start');
}
try{
 q=new Studio(root,{create:true});
 const ports=await Promise.all(['A','B'].map(launch));
 const args=[];
 for(const port of ports){
  const [read]=await discover(port);
  args.push('--paired',port,read.tool,read.pin);
  const writes=await inventory(port);
  assert.equal(writes.length,1);
  q.pair(port,writes);
 }
 g=new Gateway(options(args));
 const status=(await g.list()).filter(t=>t.name.includes('__get_editor_status_'));
 assert.equal(status.length,2);
 async function counts(){
  return Promise.all(status.map(async t=>(await g.call(t.name,{})).structuredContent.objects));
 }
 assert.deepEqual(await counts(),[0,0]);
 const routes=q.routes().sort((a,b)=>a.target.project.localeCompare(b.target.project));
 assert.notEqual(routes[0].target.instance,routes[1].target.instance);
 for(const [i,r] of routes.entries()){
  const x=i?750:250;
  const job=q.call('origen_editor_request',{route:r.id,arguments:{x_mm:x}}).info;
  await assert.rejects(dispatch(q,job.id));
  assert.deepEqual(await counts(),i?[1,0]:[0,0]);
  q.decide({op:'approve',id:job.id,pin:job.pin});
  await dispatch(q,job.id);
  const reviewed=q.overview().find(j=>j.id===job.id);
  assert.equal(reviewed.result.structuredContent.x_mm,x);
  assert.equal(reviewed.result.structuredContent.width_mm,1000);
  q.decide({op:'release',id:job.id,pin:reviewed.resultPin});
  const collect=()=>q.call('origen_studio_collect',{ticket:job.ticket}).info;
  assert.equal(collect().result.structuredContent.created,1);assert.throws(collect);
 }
 assert.deepEqual(await counts(),[1,1]);
 console.log(JSON.stringify({blenderProcesses:2,loopback:true,syntheticApprovals:true,x_mm:[250,750],
  before:[0,0],after:[1,1],replayDenied:true,unapprovedDispatchDenied:true}));
}finally{
 g?.close();q?.close();
 for(const child of children){
  if(child.pid&&child.exitCode===null&&child.signalCode===null){
   const done=once(child,'exit');child.kill();await done;
  }
 }
 await fs.rm(root,{recursive:true,force:true,maxRetries:5,retryDelay:150});
}
