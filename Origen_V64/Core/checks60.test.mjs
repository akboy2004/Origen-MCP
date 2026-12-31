import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {createServer} from 'node:http';
import {change,registrationState,supportedNode} from './connect.mjs';
import {locations,configure,disconnect} from './install60.mjs';
import {discover,options} from './pair.mjs';
import {Queue,cleanPNG} from './queue56.mjs';
import {stageImage,release} from './review56.mjs';
import {Stdio,PROTOCOLS} from './origen-mcp/src/rpc.mjs';
const png=await fs.readFile(new URL('./evidence/V56/released.png',import.meta.url));
const pair=i=>['--paired',String(8800+i),'get_status','c'.repeat(64)];
async function fixture(t){
 const dir=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'Origen 60 & टेस्ट '));
 t.after(()=>fs.rm(dir,{recursive:true,force:true,maxRetries:4,retryDelay:200}));return dir;
}
test('Node requirement follows the SQLite feature floor',()=>{
 for(const v of ['18.0.0','22.12.1','23.3.0'])assert.equal(supportedNode(v),false);
 for(const v of ['22.13.0','23.4.0','24.24.0'])assert.equal(supportedNode(v),true);
});
test('V60 install preserves V55 and V56 with CRLF, exact repair and separate removal',async t=>{
 const d=await fixture(t),site=locations(d);
 const old=change(change('# old\r\n').next,false,[],path.join(d,'desktop56.mjs')).next;
 const current=change(old,false,[],site.target).next;
 for(const v of [55,56,60])assert.ok(current.includes('origen-v'+v));
 assert.equal(change(current,true,[],site.target).next,old);
 assert.throws(()=>change(current.replace('desktop60','modified'),true,[],site.target));
 assert.equal(await registrationState(d,site.target),'absent');
});
test('up to eight additive pins, repeated pair is idempotent, changed pin refused',async t=>{
 const target=locations(await fixture(t)).target;
 let current='';
 for(let i=1;i<=8;i++)current=change(current,false,pair(i),target).next;
 assert.equal(change(current,false,pair(4),target).next,current);
 assert.throws(()=>change(current,false,[...pair(1).slice(0,3),'0'.repeat(64)],target));
 assert.throws(()=>change(current,false,pair(9),target));
 assert.throws(()=>options([...pair(3),...pair(3)]));
 assert.equal(change(current,true,[],target).next,'');
});
test('health is aggregate only, denied requests and pause cannot leak pixels or local paths',async t=>{
 const queue=await fixture(t);const q=new Queue(queue,{create:true});t.after(()=>q.close());
 const health=()=>q.call('origen_connection_health',{}).info;
 assert.equal(health().availableSlots,24);
 for(const v of [{source:'other',file:'/tmp/a'},{source:'shell'},{}])assert.throws(()=>q.call('origen_image_request',v));
 const r=q.call('origen_image_request',{source:'godot'}).info;
 assert.equal(health().availableSlots,23);
 for(const item of [r.id,r.ticket,r.pin,queue,'godot'])assert.ok(!JSON.stringify(health()).includes(item));
 const file=path.join(queue,'check.png');await fs.writeFile(file,'broken');
 await assert.rejects(stageImage(q,{queue},r,file));
 assert.equal(q.list()[0].state,'pending');
 await fs.writeFile(file,png);
 const staged=await stageImage(q,{queue},r,file);
 q.pause(true);assert.equal(health().previewsPaused,true);
 await assert.rejects(release(q,{queue},staged,staged.imageSha256));
 assert.throws(()=>q.call('origen_preview_collect',{ticket:r.ticket}));
});
async function fakeEditor(t,label){
 let changed=false,calls=0;
 const server=createServer(async(req,res)=>{
  assert.equal(req.headers.authorization,undefined);
  if(req.method==='DELETE'){res.writeHead(204);res.end();return;}
  const chunks=[];for await(const x of req)chunks.push(x);
  const m=JSON.parse(Buffer.concat(chunks));
  if(m.id===undefined){res.writeHead(202);res.end();return;}
  const tool={name:'get_status',description:changed?'different':label,inputSchema:{type:'object'},annotations:{readOnlyHint:true}};
  let result;
  if(m.method==='initialize')result={protocolVersion:m.params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:label,version:'1'}};
  else if(m.method==='tools/list')result={tools:[tool,{...tool,name:'edit'}]};
  else{
   assert.equal(m.method,'tools/call');assert.equal(m.params.name,tool.name);
   assert.deepEqual(m.params.arguments,{});calls++;result={content:[{type:'text',text:label}]};
  }
  res.writeHead(200,{'content-type':'application/json'});res.end(JSON.stringify({id:m.id,jsonrpc:'2.0',result}));
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 t.after(()=>{server.closeAllConnections();server.close();});
 const port=String(server.address().port),[tool]=await discover(port);
 return {args:['--paired',port,tool.tool,tool.pin],drift(){changed=true;},calls:()=>calls};
}
test('two live loopback fixtures and a reviewed image use the installed command, with drift blocking',async t=>{
 const d=await fixture(t),site=locations(d),home=path.join(d,'client');
 const a=await fakeEditor(t,'one'),b=await fakeEditor(t,'two');
 await configure(site,home,a.args);await configure(site,home,b.args);
 assert.equal(await registrationState(home,site.target),'registered');
 const stored=await fs.readFile(path.join(home,'config.toml'),'utf8');
 const args=JSON.parse(stored.split('args = ')[1].split('\n')[0]);
 const c=new Stdio({command:process.execPath,args},()=>{});t.after(()=>c.close());
 await c.request('initialize',{protocolVersion:PROTOCOLS[0],capabilities:{},clientInfo:{name:'test',version:'1'}},15000);c.notify('notifications/initialized');
 const list=(await c.request('tools/list',{},15000)).tools;
 assert.equal(list.length,12);
 const call=(name,values={})=>c.request('tools/call',{name,arguments:values},12000);
 const first=list.find(x=>x.name.startsWith('editor__')),second=list.find(x=>x.name.startsWith('editor2__'));
 assert.equal((await call(first.name)).content[0].text,'one');
 assert.equal((await call(second.name)).content[0].text,'two');
 b.drift();
 try{assert.equal((await call(second.name)).isError,true);}catch(e){if(e.code==='ERR_ASSERTION')throw e;assert.match(e.message,/rejected|unknown|invalid|fail/i);}
 assert.equal(b.calls(),1);
 assert.equal((await call(first.name)).content[0].text,'one');
 const job=(await call('origen_image_request',{source:'unity'})).structuredContent;
 assert.ok(job?.ticket);const key={ticket:job.ticket};
 assert.equal((await call('origen_preview_collect',key)).isError,true);
 const q=new Queue(site.queue);
 try{
  const file=path.join(d,'private-image.png');await fs.writeFile(file,png);
  const row=await stageImage(q,site,q.list()[0],file);
  assert.equal((await call('origen_preview_collect',key)).isError,true);
  await release(q,site,row,row.imageSha256);
  const captured=await call('origen_preview_collect',key);
  assert.deepEqual(Buffer.from(captured.content[1].data,'base64'),cleanPNG(png));
  assert.ok(!JSON.stringify(captured).includes('private-image'));
  assert.equal((await call('origen_preview_collect',key)).isError,true);
 }finally{q.close();c.close();}
 assert.equal((await disconnect(site,home)).state,'removed');
});
test('Unreal direct local output import needs the original job fingerprint, image and receipt',async t=>{
 const {prepareExternal,claim}=await import('./review56.mjs');
 const {sha}=await import('./queue56.mjs');
 const queue=await fixture(t),q=new Queue(queue,{create:true});t.after(()=>q.close());
 const info=q.call('origen_preview_request',{engine:'unreal',shape:'cube',size_mm:125,color:'abc123'}).info;
 const row=await claim(q,{queue},info);
 const d=path.join(queue,'OrigenV56-'+row.pin.slice(0,12)+'-101');
 await fs.mkdir(d);
 const receipt={job:row.id,engine:'unreal',shape:'cube',size_mm:125,plan_sha256:row.pin,png_sha256:sha(png)};
 const write=async b=>fs.writeFile(path.join(d,'capture.json'),JSON.stringify(b));
 await fs.writeFile(path.join(d,'capture.png'),png);await write({...receipt,job:'bad'});
 await assert.rejects(prepareExternal(q,{queue},row,d));
 await write(receipt);await assert.rejects(prepareExternal(q,{queue},row,queue));
 assert.equal((await prepareExternal(q,{queue},row,d)).state,'review');
 assert.throws(()=>q.call('origen_preview_collect',{ticket:info.ticket}));
});
test('packaged launchers reference present V64 entrypoints',async()=>{
 for(const [control,action] of Object.entries({'../CONNECT.cmd':'quick','CONNECT.cmd':'quick','../CHECK.cmd':'check','../REVIEW.cmd':'review','../OPTIONS.cmd':'menu'})){
  const script=await fs.readFile(new URL(control,import.meta.url),'utf8');
  const prefix=control.startsWith('../')?'Core\\':'';
  assert.ok(script.includes('"%~dp0'+prefix+'launch61.mjs" '+action));
  assert.ok(script.includes('set "NODE_OPTIONS="'));assert.ok(script.includes('set "NODE_PATH="'));
 }
 for(const script of ['launch61.mjs','install61.mjs','desktop64.mjs'])await fs.access(new URL(script,import.meta.url));
});
