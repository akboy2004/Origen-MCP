import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {Queue,planText,cleanPNG,sha,queueTools} from './queue56.mjs';
import {claim,prepareExternal,release,capture,pinBlender,recoverBlender} from './review56.mjs';
import {locations,configure,disconnect,inspectInstall} from './install60.mjs';
import {change} from './connect.mjs';
const folder=async t=>{
 const f=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'V60 private test-'));
 t.after(()=>fs.rm(f,{force:true,recursive:true,maxRetries:5,retryDelay:200}));return f;
};
const p={engine:'unity',shape:'sphere',size_mm:500,color:'da9a3f'};
const png=await fs.readFile(fileURLToPath(new URL('./evidence/V55/capture.png',import.meta.url)));
async function fixture(t,args=p){
 const queue=await folder(t);let time=200;
 const q=new Queue(queue,{create:true,now:()=>time});
 t.after(()=>q.close());
 const call=(suffix,data)=>q.call('origen_preview_'+suffix,data).info;
 const job=call('request',args);
 return {q,queue,job,call,site:{queue},dir:path.join(queue,'job-'+job.id),key:{ticket:job.ticket},advance:()=>time+=1800001};
}
test('canonical editor plans match exact UTF-8 format',()=>{
 assert.equal(planText(p),'{"color":"da9a3f","engine":"unity","shape":"sphere","size_mm":500}');
 for(const extra of [{size_mm:1},{size_mm:5001},{shape:'mesh'},{color:'aa3AAA'},{path:'test'},{engine:'shell'},{size_mm:1.22}])assert.throws(()=>planText({...p,...extra}));
 assert.deepEqual(queueTools.map(x=>x.name),['origen_preview_request','origen_preview_status','origen_preview_collect','origen_preview_cancel']);
});
test('owner actions stay outside MCP, unknown tickets are not accepted',async t=>{
 const {call,job,q,key}=await fixture(t);
 for(const action of ['list','release','pause','render','approve','claim'])assert.throws(()=>call(action,key));
 assert.throws(()=>call('status',{ticket:'a'.repeat(64)}));
 assert.throws(()=>call('status',{...key,file:'something'}));
 assert.throws(()=>call('collect',key));
 assert.throws(()=>q.transition(job.id,'0'.repeat(64),'claim'));
 assert.equal(call('status',key).state,'pending');
 assert.ok(!JSON.stringify(q.list()).includes(key.ticket));
});
test('pause cancels in-flight requests and survives reopen',async t=>{
 const {q,queue,call,key}=await fixture(t);
 q.pause(true);
 assert.equal(call('status',key).state,'cancelled');
 const second=new Queue(queue,{now:q.now});
 try{assert.ok(second.control());assert.throws(()=>call('request',p));second.pause(false);}
 finally{second.close();}
 assert.equal(call('status',key).state,'cancelled');assert.equal(call('request',p).state,'pending');
});
test('expired and cancelled jobs cannot produce pixels',async t=>{
 const {q,site,call,key,advance,job}=await fixture(t);
 const row=await claim(q,site,job);
 call('cancel',key);
 await assert.rejects(capture(q,site,row,png));
 advance();assert.throws(()=>call('status',key));assert.equal(q.list().length,0);
});
test('limited capacity rejects the 25th request and recovers on expiry',async t=>{
 const {call,advance}=await fixture(t);
 for(let i=1;i<24;i++)call('request',p);
 assert.throws(()=>call('request',p));advance();assert.equal(call('request',p).state,'pending');
});
test('clean PNG is stable, strips ancillary fields and rejects corruption',()=>{
 const out=cleanPNG(png);
 assert.deepEqual(cleanPNG(out),out);assert.ok(!out.includes(Buffer.from('tEXt')));
 for(const bytes of [Buffer.alloc(10),Buffer.alloc(5*1024*1024),png.subarray(0,-5)])assert.throws(()=>cleanPNG(bytes));
 const bad=Buffer.from(out);bad[45]^=1;assert.throws(()=>cleanPNG(bad));
});
for(const engine of ['unity','unreal'])test(engine+' simulated receipt binds a plan, size, shape and exact image to a one-time collection',async t=>{
 const {q,site,dir,job,key,call}=await fixture(t,{...p,engine});
 const row=await claim(q,site,job);
 const proof={job:job.id,engine,shape:p.shape,size_mm:p.size_mm,png_sha256:sha(png),plan_sha256:row.pin};
 await fs.writeFile(path.join(dir,'capture.png'),png);
 for(const fields of [{job:'0'.repeat(32)},{shape:'cube'},{size_mm:20},{engine:'other'},{plan_sha256:'x'},{png_sha256:'x'}]){
  await fs.writeFile(path.join(dir,'capture.json'),JSON.stringify({...proof,...fields}));
  await assert.rejects(prepareExternal(q,site,row));
 }
 await fs.writeFile(path.join(dir,'capture.json'),JSON.stringify(proof));
 const review=await prepareExternal(q,site,row);
 await assert.rejects(release(q,site,review,'wrong'));
 assert.throws(()=>call('collect',key));
 await release(q,site,review,review.imageSha256);
 const other=new Queue(site.queue,{now:()=>200});
 try{
  const response=other.call('origen_preview_collect',key);
  assert.deepEqual(response.png,cleanPNG(png));assert.throws(()=>call('collect',key));
  assert.equal(call('status',key).state,'collected');
 }finally{other.close();}
});
test('replacement of reviewed image blocks release',async t=>{
 const {q,site,dir,job}=await fixture(t);
 const review=await capture(q,site,await claim(q,site,job),png);
 await fs.writeFile(path.join(dir,'review.png'),'changed');
 await assert.rejects(release(q,site,review,review.imageSha256));
});
test('changed local plan cannot be used after claim',async t=>{
 const {q,site,dir,job}=await fixture(t);
 const row=await claim(q,site,job);
 await fs.writeFile(path.join(dir,'plan.json'),'{}');
 await assert.rejects(capture(q,site,row,png));
});
test('local Blender executable cannot be a relative path or arbitrary program',async()=>{
 await assert.rejects(pinBlender('blender'));
 await assert.rejects(pinBlender(process.execPath));
});
test('V55 entry is preserved when a new local version is installed and removed',async t=>{
 const site=locations(await folder(t)),before=change('user = "preserve"\n').next;
 const after=change(before,false,[],site.target).next;
 assert.match(after,/origen-v55/);assert.match(after,/origen-v60/);
 assert.equal(change(after,true,[],site.target).next,before);
 assert.throws(()=>change(after+'other = true\n',true,[],site.target));
});
test('side-by-side install and repeat do not repin a modified runtime',async t=>{
 const dir=await folder(t),site=locations(dir),home=path.join(dir,'client');
 const first=await configure(site,home);
 assert.equal(first.state,'registered');
 assert.equal((await configure(site,home)).state,'already registered');
 const old=await fs.readFile(site.target);
 await fs.writeFile(site.target,'changed');
 await assert.rejects(inspectInstall(site));await assert.rejects(configure(site,home));
 assert.equal(await fs.readFile(site.target,'utf8'),'changed');
 await fs.writeFile(site.target,old);
 assert.ok((await disconnect(site,home,true)).retained);
 assert.equal(await fs.readFile(path.join(home,'config.toml'),'utf8'),'');
});
test('equal plans cannot exchange capture receipts across jobs',async t=>{
 const {q,site,dir,job,call}=await fixture(t);
 const row=await claim(q,site,job);
 const another=await claim(q,site,call('request',p));
 assert.notEqual(row.pin,another.pin);
 const otherDir=path.join(site.queue,'job-'+another.id);
 const proof={job:job.id,engine:p.engine,shape:p.shape,size_mm:p.size_mm,png_sha256:sha(png),plan_sha256:row.pin};
 for(const folder of [dir,otherDir]){
  await fs.writeFile(path.join(folder,'capture.json'),JSON.stringify(proof));
  await fs.writeFile(path.join(folder,'capture.png'),png);
 }
 await assert.rejects(prepareExternal(q,site,another));
 assert.equal((await prepareExternal(q,site,row)).state,'review');
});
test('recovery after interruption checks local files without starting a new render or releasing the image',async t=>{
 const {q,site,dir,job,key,call}=await fixture(t,{...p,engine:'blender'});
 const row=await claim(q,site,job);
 await fs.writeFile(path.join(dir,'preview.png'),png);
 await assert.rejects(recoverBlender(q,site,row));
 await fs.writeFile(path.join(dir,'preview.blend'),Buffer.alloc(128));
 await fs.writeFile(path.join(dir,'review.png'),cleanPNG(png));
 const reopened=new Queue(site.queue,{now:q.now});
 try{
  const review=await recoverBlender(reopened,site,reopened.list()[0]);
  assert.equal(review.state,'review');
  assert.throws(()=>call('collect',key));
  await assert.rejects(recoverBlender(reopened,site,row));
  await release(reopened,site,review,review.imageSha256);
  assert.equal(call('collect',key).state,'collected');
 }finally{reopened.close();}
});
test('expired record is inaccessible after the clock advances while closed',async t=>{
 const {q,site,call,key,advance}=await fixture(t);
 advance();
 const reopened=new Queue(site.queue,{now:q.now});
 try{
  assert.deepEqual(reopened.list(),[]);
  assert.throws(()=>call('status',key));
 }finally{reopened.close();}
});
test('pause blocks stale local review and a previously released image',async t=>{
 const {q,site,job,call,key}=await fixture(t);
 const review=await capture(q,site,await claim(q,site,job),png);
 await release(q,site,review,review.imageSha256);
 const other=new Queue(site.queue,{now:q.now});
 try{other.pause(true);other.pause(false);}finally{other.close();}
 assert.throws(()=>call('collect',key));
 await assert.rejects(release(q,site,review,review.imageSha256));
 assert.equal(call('status',key).state,'cancelled');
});
import {localOBJ,parseOBJ} from './obj56.mjs';
const triangle='v 0 0 0\nv 2 0 0\nv 0 2 0\nf 1 2 3\n';
test('model preview requests are Blender-only and cannot supply a path',()=>{
 assert.throws(()=>planText({...p,shape:'local_mesh'}));
 const model={...p,engine:'blender',shape:'local_mesh'};
 assert.throws(()=>planText({...model,file:'chosen.obj'}));
 assert.equal(JSON.parse(planText(model)).shape,'local_mesh');
});
test('OBJ geometry is centered and normalized, unrelated data is discarded',()=>{
 const info=parseOBJ(Buffer.from('# private\no private\nusemtl private\n'+triangle.replace('1 2 3','-3 -2 -1')));
 assert.deepEqual(JSON.parse(info.payload),{vertices:[[-.5,-.5,0],[.5,-.5,0],[-.5,.5,0]],faces:[[0,1,2]]});
 const dir=Buffer.from(triangle+'g group\n');
 assert.notEqual(info.sourcePin,parseOBJ(dir).sourcePin);
 assert.equal(info.pin,parseOBJ(dir).pin);
});
test('malformed and externally referenced OBJ variants are refused',()=>{
 for(const raw of ['mtllib local.mtl','call other.obj','csh command','f 1 2 2','f 1 2 4','v Nan 0 0','v 0 1e200 0','f 0 2 3','f 3 2 1 2 3','v 0 1 2 3','#'+'a'.repeat(3000)])
  assert.throws(()=>parseOBJ(Buffer.from(triangle+raw)));
 assert.throws(()=>parseOBJ(Buffer.alloc(4194305)));
 assert.throws(()=>parseOBJ(Buffer.from('v 1 2 3\n'.repeat(50001))));
});
test('operator path must be a real local OBJ file and stay outside MCP',async t=>{
 const dir=await folder(t),file=path.join(dir,'sample.obj');
 await fs.writeFile(file,triangle);
 assert.equal((await localOBJ(file)).vertices,3);
 await assert.rejects(localOBJ('sample.obj'));
 await assert.rejects(localOBJ(file+'.txt'));
 if(process.platform!=='win32'){
  const link=path.join(dir,'link.obj');await fs.symlink(file,link);
  await assert.rejects(localOBJ(link));
 }
});
