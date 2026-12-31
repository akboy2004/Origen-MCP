import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {createServer} from 'node:http';
import {once} from 'node:events';
import {spawn} from 'node:child_process';
import {Studio} from './studio61.mjs';
import {dispatch,inventory,reviewResult} from './routes61.mjs';
import {startPanel} from './panel61.mjs';
import {options,discover} from './pair.mjs';
import {Gateway} from './origen-mcp/src/gateway.mjs';
import {change} from './connect.mjs';
import {locations,configure,disconnect,inspectInstall} from './install61.mjs';

async function folder(t){
 const d=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'Origen & टेस्ट 62 '));
 t.after(()=>fs.rm(d,{recursive:true,force:true,maxRetries:5,retryDelay:200}));return d;
}
async function queue(t,now=Date.now){
 const q=new Studio(await folder(t),{create:true,now});t.after(()=>q.close());return q;
}
const create=(q,engine='unity')=>q.call('origen_scene_request',{engine,steps:[{op:'box',id:'Demo'}]}).info;
const approve=(q,{id,pin})=>q.decide({op:'approve',id,pin});
const request=(q,r,n=3)=>q.call('origen_editor_request',{route:r.id,arguments:{n}}).info;
const status=(q,{ticket})=>q.call('origen_studio_status',{ticket}).info.state;
async function editor(t,i){
 const f={target:{project:'demo'+i,instance:'process'+i},calls:0,reads:0};
 const h=createServer(async(req,res)=>{
  if(req.method==='DELETE'){res.writeHead(204).end();return;}
  let raw='';for await(const part of req)raw+=part;
  const {id,method,params}=JSON.parse(raw);
  if(id===undefined){res.writeHead(202).end();return;}
  const empty={type:'object',properties:{},additionalProperties:false};
  const tool={name:'set_size',description:f.description||'Set width',inputSchema:{...empty,properties:{n:{type:'integer'}},required:['n']},
   outputSchema:{...empty,properties:{value:{type:'integer'}},required:['value']},_meta:{'origen/target':f.target}};
  let result;
  if(method==='initialize')result={protocolVersion:params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'editor',version:'1'}};
  else if(method==='tools/list'){
   if(f.pause)await f.pause();
   result={tools:[tool,{...tool,name:'no_binding',_meta:{}},{name:'get_status',annotations:{readOnlyHint:true},inputSchema:empty}]};
  }else if(params.name==='get_status'){f.reads++;result={content:[{type:'text',text:'ok'}]};}
  else{
   assert.deepEqual(params._meta['origen/target'],f.target);
   f.calls++;if(f.drop){res.destroy();return;}
   result={content:[{type:'text',text:'Done'}],structuredContent:{value:f.wrong?'bad':params.arguments.n}};
  }
  res.writeHead(200,{'content-type':'application/json'}).end(JSON.stringify({jsonrpc:'2.0',id,result}));
 });
 h.listen(0,'127.0.0.1');await once(h,'listening');t.after(()=>{h.closeAllConnections();h.close();});
 f.port=String(h.address().port);return f;
}
test('eight distinct status listeners and two independent project-bound write routes',async t=>{
 const q=await queue(t),servers=await Promise.all(Array.from({length:8},(_,i)=>editor(t,i))),args=[];
 for(const f of servers){
  const [r]=await discover(f.port);args.push('--paired',f.port,r.tool,r.pin);
 }
 const g=new Gateway(options(args));t.after(()=>g.close());
 const tools=(await g.list()).filter(x=>x.name.includes('__get_status_'));
 assert.equal(tools.length,8);for(const x of tools)assert.equal((await g.call(x.name,{})).content[0].text,'ok');
 assert.ok(servers.every(x=>x.reads===1&&!x.calls));
 for(const f of servers.slice(0,2)){const list=await inventory(f.port);assert.equal(list.length,1);q.pair(f.port,list);}
 for(const r of q.routes()){
  const x=request(q,r);approve(q,x);await dispatch(q,x.id);
  const row=q.overview()[0];assert.deepEqual(row.plan.target,r.target);assert.deepEqual(row.result.structuredContent,{value:3});
  q.decide({id:x.id,pin:row.resultPin,op:'release'});
  const get=()=>q.call('origen_studio_collect',{ticket:x.ticket});
  assert.equal(get().info.result.editorText,'Done');assert.throws(get);
 }
 assert.deepEqual(servers.map(f=>f.calls),[1,1,0,0,0,0,0,0]);
});
test('project, instance and metadata drift stop dispatch even at identical port',async t=>{
 const q=await queue(t),f=await editor(t,1);q.pair(f.port,await inventory(f.port));const [r]=q.routes();
 for(const k of ['project','instance','description']){
  const obj=k==='description'?f:f.target,old=obj[k];
  const x=request(q,r);approve(q,x);obj[k]='changed';await dispatch(q,x.id);obj[k]=old;
  assert.equal(q.overview()[0].result.status,'uncertain');assert.equal(f.calls,0);
 }
 assert.throws(()=>request(q,r,'wrong'));
});
test('unpair while metadata is pending, no stale write or late result',async t=>{
 const q=await queue(t),f=await editor(t,1);q.pair(f.port,await inventory(f.port));
 const x=request(q,q.routes()[0]);approve(q,x);
 const hold=Promise.withResolvers(),ready=Promise.withResolvers();
 f.pause=()=>{ready.resolve();return hold.promise;};
 const call=dispatch(q,x.id);await ready.promise;q.unpair(f.port);hold.resolve();await call;
 assert.equal(status(q,x),'uncertain');assert.equal(f.calls,0);await assert.rejects(dispatch(q,x.id));
});
test('wrong output and dropped reply after a write stay uncertain and never replay',async t=>{
 const q=await queue(t),f=await editor(t,1);q.pair(f.port,await inventory(f.port));
 for(const k of ['wrong','drop']){
  f[k]=true;const x=request(q,q.routes()[0]);approve(q,x);await dispatch(q,x.id);f[k]=false;
  assert.equal(q.overview()[0].result.status,'uncertain');await assert.rejects(dispatch(q,x.id));
 }
 assert.equal(f.calls,2);
});
test('bounded structured data, Unicode, omitted content and invalid properties',()=>{
 const b=reviewResult({content:[{type:'text',text:'a'.repeat(5999)+'😀'},{type:'image'}],structuredContent:{x:'z'.repeat(12000)}});
 assert.equal(b.editorText.length,5999);assert.equal(b.omittedBlocks,1);
 assert.ok(b.truncated&&b.structuredOmitted&&!b.structuredContent);
 assert.throws(()=>reviewResult({structuredContent:JSON.parse('{"__proto__":0}')}));
 assert.throws(()=>reviewResult({structuredContent:{x:NaN}}));
});
test('cross-process rate budget, argument size, step expansion and approval lifetime',async t=>{
 let now=100;const q=await queue(t,()=>now),other=new Studio(q.folder,{now:()=>now});t.after(()=>other.close());
 q.pair('8000',[{target:{project:'A',instance:'B'},tool:'paint',pin:'c'.repeat(64),spec:{type:'object'}}]);
 const [r]=q.routes();assert.throws(()=>request(q,r,'😀'.repeat(4096)));
 for(let i=0;i<12;i++)request(q,r);
 assert.throws(()=>request(other,r));now+=60000;request(other,r);
 const x=create(q);approve(q,x);now+=120000;assert.throws(()=>q.claim('unity'));assert.equal(status(q,x),'cancelled');
 assert.throws(()=>q.call('origen_scene_request',{engine:'unity',steps:[{op:'box',id:'X',position_mm:[1000000,0,0],copies:2,step_mm:[1,0,0]}]}));
});
test('restart closes a stale authorization and running claim, active sessions cannot be replaced',async t=>{
 const q=await queue(t);
 const a=create(q),b=create(q,'blender');approve(q,a);approve(q,b);const job=q.claim('blender');
 const file=path.join(q.folder,'studio61.json');
 await fs.writeFile(file,JSON.stringify({pid:2147483647}),{mode:0o600});
 await fs.writeFile(file+'.pending','{"port":',{mode:0o600});
 const panel=await startPanel(q);
 try{
  await assert.rejects(fs.access(file+'.pending'));
  assert.equal(status(q,a),'cancelled');assert.equal(status(q,b),'uncertain');assert.equal(q.live(job),false);
  await assert.rejects(startPanel(q));assert.ok(!(await fs.readFile(file,'utf8')).includes(new URL(panel.url).hash.slice(1)));
  if(process.platform!=='win32')assert.equal((await fs.stat(file)).mode&0o077,0);
  const x=create(q);approve(q,x);
 }finally{await panel.close();}
 assert.equal(q.overview()[0].state,'cancelled');await assert.rejects(fs.access(file));
});
test('only one of eight simultaneous SQLite clients can claim, even after abrupt exit',async t=>{
 const q=await queue(t);const x=create(q);approve(q,x);
 const code=`import {Studio} from ${JSON.stringify(new URL('./studio61.mjs',import.meta.url))};
 const db=new Studio(process.argv[1]);try{db.claim('unity');process.exit(0)}catch{process.exit(10)}`;
 const exits=await Promise.all(Array.from({length:8},async()=>{
  const c=spawn(process.execPath,['--input-type=module','-e',code,q.folder],{stdio:'ignore'});return (await once(c,'exit'))[0];
 }));
 assert.equal(exits.filter(x=>x===0).length,1);assert.equal(exits.filter(x=>x===10).length,7);
 assert.equal(status(q,x),'running');q.endSession();assert.equal(status(q,x),'uncertain');
});
test('V64 coexists with V61 on a Unicode path, install twice, fail on drift, restore, retire',async t=>{
 const d=await folder(t),home=path.join(d,'client'),site=locations(d);
 await fs.mkdir(home,{mode:0o700});
 const old=change('# पहले\r\n',false,[],path.join(d,'desktop61.mjs')).next;
 const file=path.join(home,'config.toml');await fs.writeFile(file,old,{mode:0o600});
 const first=await configure(site,home);assert.equal(await fs.readFile(first.backup,'utf8'),old);
 assert.equal((await configure(site,home)).state,'already registered');
 const active=await fs.readFile(file,'utf8');assert.match(active,/origen-v64/);assert.ok(active.startsWith(old));
 const tmp=path.join(site.core,'interrupted.part');await fs.writeFile(tmp,'half');
 await assert.rejects(inspectInstall(site));await fs.unlink(tmp);
 await fs.appendFile(file,'# concurrent change');await assert.rejects(configure(site,home));
 assert.ok((await fs.readFile(file,'utf8')).endsWith('# concurrent change'));
 await fs.writeFile(file,active);
 const result=await disconnect(site,home,true);
 assert.equal(await fs.readFile(file,'utf8'),old);assert.ok(result.retained);await assert.rejects(fs.access(site.root));
});
test('incomplete session staging cannot follow a link or remove another file',async t=>{
 const q=await queue(t),f=path.join(q.folder,'other'),stage=path.join(q.folder,'studio61.json.pending');
 await fs.writeFile(f,'must survive',{mode:0o600});
 await fs.link(f,stage);
 await assert.rejects(startPanel(q));assert.equal(await fs.readFile(f,'utf8'),'must survive');
 assert.equal((await fs.lstat(f)).nlink,2);
});
test('collected results cannot be recovered by a second process or after restart',async t=>{
 const q=await queue(t),x=create(q);approve(q,x);
 const result=q.complete(q.claim('unity'),{status:'applied',created:1});
 q.decide({id:x.id,pin:result.resultPin,op:'release'});
 const code=`import {Studio} from ${JSON.stringify(new URL('./studio61.mjs',import.meta.url))};
 let ticket='';for await(const chunk of process.stdin)ticket+=chunk;
 const db=new Studio(process.argv[1]);
 try{const result=db.call('origen_studio_collect',{ticket});process.exitCode=result.info.result.created===1?0:11}
 catch{process.exitCode=10}finally{db.close()}`;
 const results=await Promise.all(Array.from({length:4},async()=>{
  const child=spawn(process.execPath,['--input-type=module','-e',code,q.folder],{stdio:['pipe','ignore','ignore']});
  child.stdin.end(x.ticket);
  return (await once(child,'exit'))[0];
 }));
 assert.deepEqual(results.sort((a,b)=>a-b),[0,10,10,10]);
 assert.equal(status(q,x),'collected');assert.ok(!q.overview()[0].result);
});
test('ChatGPT discovers all connected editor routes as servers join, including standard read-only MCP',async t=>{
 const {ChatAccess}=await import('./chat64.mjs');
 const q=await queue(t),a=await editor(t,1),b=await editor(t,2);
 q.pair(a.port,await inventory(a.port));
 const standard=await inventory(b.port,true);
 assert.deepEqual(standard.map(x=>x.tool),['get_status']);
 const chat=new ChatAccess(q);
 chat.change({mode:'tunnel'});
 const catalog=()=>chat.call('tunnel','origen_editor_catalog',{});
 assert.equal(catalog().total,1);
 q.pair(b.port,standard);
 assert.equal(catalog().total,2);
 for(const item of catalog().tools){
  const job=chat.call('tunnel','origen_editor_request',{route:item.route,arguments:item.tool==='get_status'?{}:{n:42}});
  approve(q,job);await dispatch(q,job.id);
  const row=q.overview().find(r=>r.id===job.id);
  assert.equal(row.result.status,'returned');q.decide({id:job.id,pin:row.resultPin,op:'release'});
  const collect=()=>chat.call('tunnel','origen_studio_collect',{ticket:job.ticket});
  assert.equal(collect().state,'collected');assert.throws(collect);
 }
 assert.equal(a.calls,1);assert.equal(b.reads,1);
});
