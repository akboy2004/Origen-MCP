// Deliberately interrupt our own disposable SQLite writer, then compete for one release.
// No client connections, inherited configuration or real projects.
import {fork} from 'node:child_process';
import {once} from 'node:events';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {Queue,sha} from './queue56.mjs';
import {claim,capture,release} from './review56.mjs';
const script=fileURLToPath(import.meta.url);
const runner=process.argv[2];
if(runner){
 // Only our parent process provides a temporary workspace through IPC.
 if(!process.send||!['writer','reader'].includes(runner))throw Error('Run without arguments.');
 const [{dir,key}]=await once(process,'message');
 const q=new Queue(dir);
 if(runner==='writer'){
  q.db.exec("BEGIN IMMEDIATE; UPDATE jobs SET state='released'");
  process.send('open');
  await once(process,'disconnect');
  q.close();
 }else{
  process.send('ready');
  await once(process,'message');
  let result='blocked';
  try{result=sha(q.call('origen_preview_collect',key).png);}catch{}
  q.close();
  process.send(result,()=>process.disconnect());
 }
}else{
 const dir=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'V56-crash-fixture-'));
 const children=[];
 let q;
 async function worker(kind,key){
  const child=fork(script,[kind],{cwd:dir,stdio:['ignore','ignore','inherit','ipc'],timeout:20000});
  children.push(child);
  const first=once(child,'message',{signal:AbortSignal.timeout(12000)});
  child.send({dir,key});
  assert.equal((await first)[0],kind==='writer'?'open':'ready');
  return child;
 }
 try{
  q=new Queue(dir,{create:true});
  const job=q.call('origen_preview_request',{engine:'unity',shape:'cube',color:'92abf5',size_mm:780}).info;
  const key={ticket:job.ticket};
  const row=await claim(q,{queue:dir},job);
  const review=await capture(q,{queue:dir},row,await fs.readFile(new URL('./evidence/V56/released.png',import.meta.url)));
  q.close();q=null;
  const child=await worker('writer',key);
  const exit=once(child,'exit');
  child.kill('SIGKILL');
  await exit;
  q=new Queue(dir);
  assert.equal(q.list()[0].state,'review');
  assert.throws(()=>q.call('origen_preview_collect',key));
  await release(q,{queue:dir},review,review.imageSha256);
  const clients=await Promise.all(Array.from({length:4},()=>worker('reader',key)));
  const results=await Promise.all(clients.map(async c=>{
   const result=once(c,'message',{signal:AbortSignal.timeout(12000)});
   c.send('collect');
   return (await result)[0];
  }));
  assert.equal(results.filter(v=>v===review.imageSha256).length,1);
  assert.equal(results.filter(v=>v==='blocked').length,3);
  assert.equal(q.list()[0].state,'collected');
  assert.equal(q.db.prepare('PRAGMA integrity_check').get().integrity_check,'ok');
  console.log(JSON.stringify({disposable:true,writerInterrupted:true,uncommittedReleaseRolledBack:true,readers:4,imagesDelivered:1,duplicatesDenied:3,integrityCheck:true}));
 }finally{
  q?.close();
  for(const child of children)if(!child.signalCode&&child.exitCode===null)child.kill('SIGKILL');
  await fs.rm(dir,{recursive:true,force:true,maxRetries:5,retryDelay:200});
 }
}
