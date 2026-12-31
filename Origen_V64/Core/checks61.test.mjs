import test from 'node:test';
import {createServer} from 'node:http';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import assert from 'node:assert/strict';
import {Studio,studioTools} from './studio61.mjs';
import {startPanel} from './panel61.mjs';
import {inventory,dispatch} from './routes61.mjs';
import {locations,configure,disconnect,probe61} from './install61.mjs';
import {change} from './connect.mjs';
const scene={engine:'blender',steps:[{id:'Road',op:'box',scale_percent:[150,100,20],copies:3,step_mm:[2000,0,0]}]};
async function temp(t){
 const d=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'Origen 61 + '));t.after(()=>fs.rm(d,{recursive:true,force:true,maxRetries:5,retryDelay:250}));return d;
}
async function setup(t,now=Date.now){
 const d=await temp(t);const q=new Studio(d,{create:true,now});t.after(()=>q.close());return q;
}
const create=q=>q.call('origen_scene_request',scene).info;
const decide=(q,row,op)=>q.decide({id:row.id,op,pin:op==='release'?row.resultPin:row.pin});
const use=(q,ticket,op)=>q.call('origen_studio_'+op,{ticket}).info;
test('V61 registration preserves the previous entry and additive status ports',()=>{
 let text=change('',false,[],path.resolve('desktop60.mjs')).next;
 const target=path.resolve('desktop61.mjs'),old=text;
 for(let i=0;i<8;i++)text=change(text,false,['--paired',String(8000+i),'get_status','f'.repeat(64)],target).next;
 assert.match(text,/origen-v61/);assert.equal(change(text,true,[],target).next,old);
});
test('V64 disposable install probes all tools, backs up and restores a different entry',async t=>{
 const d=await temp(t),site=locations(d),h=path.join(d,'home');await fs.mkdir(h,{mode:0o700});
 const file=path.join(h,'config.toml'),old='# my app\n';
 await fs.writeFile(file,old,{mode:0o600});
 assert.equal((await configure(site,h)).state,'registered');assert.equal((await probe61(site.target)).length,26);
 const q=new Studio(site.queue);create(q);q.pair('8765',[{target:{project:'demo',instance:'one'},tool:'get_status',pin:'a'.repeat(64),spec:{type:'object'}}]);q.close();
 await disconnect(site,h);assert.equal(await fs.readFile(file,'utf8'),old);
 const next=new Studio(site.queue);assert.equal(next.control(),true);assert.equal(next.routes().length,0);assert.equal(next.overview()[0].state,'cancelled');next.close();
});
test('review, bounded expansion, double-claim rejection, single collection',async t=>{
 const q=await setup(t);const x=create(q);
 assert.equal(studioTools.length,17);
 assert.throws(()=>q.claim('blender'));assert.throws(()=>decide(q,{...x,pin:'x'},'approve'));
 decide(q,x,'approve');assert.throws(()=>q.claim('unity'));
 const job=q.claim('blender');assert.equal(job.plan.steps.length,3);assert.deepEqual(job.plan.steps[2].position_mm,[4000,0,0]);assert.throws(()=>q.claim('blender'));
 assert.throws(()=>q.complete({...job,claim:'x'},{}));const ready=q.complete(job,{status:'applied'});
 assert.throws(()=>q.complete(job,{}));assert.throws(()=>use(q,x.ticket,'collect'));
 assert.throws(()=>decide(q,{...ready,resultPin:'f'.repeat(64)},'release'));decide(q,ready,'release');
 assert.equal(use(q,x.ticket,'collect').result.status,'applied');assert.throws(()=>use(q,x.ticket,'collect'));
 assert(!JSON.stringify(q.log()).includes(x.ticket));
});
test('cancel, expiry, pause and uncertain state never replay an action',async t=>{
 let tm=10;const q=await setup(t,()=>tm);let x=create(q);decide(q,x,'approve');
 const y=create(q);assert.throws(()=>decide(q,y,'approve'));use(q,y.ticket,'cancel');
 const claimed=q.claim('blender');assert.throws(()=>use(q,x.ticket,'cancel'));
 q.pause(true);assert.equal(use(q,x.ticket,'status').state,'uncertain');assert.throws(()=>q.complete(claimed,{}));assert.throws(()=>create(q));
 q.pause(false);x=create(q);tm+=1800000;assert.throws(()=>decide(q,x,'approve'));
});
test('studio plan validation and capacity',async t=>{
 const q=await setup(t);
 for(const step of [{id:'X',op:'transform'},{id:'X',op:'duplicate'}, {id:'X',op:'paint'},
 {id:'X',op:'box',rgb:'blue99'}, {id:'X',op:'box',copies:2}, {id:'../x',op:'box'},
 {id:'X',op:'box',script:'no'}, {op:'box',id:'Y',step_mm:[0,0,0],copies:3}]){
  assert.throws(()=>q.call('origen_scene_request',{engine:'unity',steps:[step]}));
 }
 assert.throws(()=>q.call('origen_scene_request',{engine:'unreal',steps:[{op:'box',id:'Y',rgb:'aabbcc'}]}));
 for(let i=0;i<32;i++)create(q);assert.throws(()=>create(q));
});
test('all 7 character actions routed, no implicit edits',async t=>{
 const q=await setup(t);
 for(const a of [{action:'source_report'},{action:'rig_report'},{action:'conform_identity'},{action:'preview_lod',lod:0},{action:'preview_morph',name:'Blink',weight_percent:30},{action:'fit_surface',weight_percent:20,limit_mm:3},{action:'inflate_group',name:'finger_L',weight_percent:30,limit_mm:2}]){
  const j=q.call('origen_metahuman_request',a).info;assert.equal(j.engine,a.limit_mm?'blender':'unreal');assert.equal(j.state,'pending');
 }
 assert.throws(()=>q.call('origen_metahuman_request',{action:'inflate_group',name:'x',weight_percent:200,limit_mm:3}));
});
test('dashboard separates operator and editor and blocks stale or cross-origin approvals',async t=>{
 const q=await setup(t),panel=await startPanel(q);t.after(()=>panel.close());
 const {origin,hash}=new URL(panel.url),auth=hash.slice(1);
 const native=JSON.parse(await fs.readFile(path.join(q.folder,'studio61.json'))).token;
 const send=(url,token,body,originHeader=origin)=>fetch(origin+url,{method:body?'POST':'GET',headers:{authorization:'Bearer '+token,'content-type':'application/json',...(originHeader?{origin:originHeader}:{})},body:body?JSON.stringify(body):undefined});
 assert.equal((await send('/state',native)).status,401);
 for(const route of ['/','/studio.js','/studio.css']){
  const page=await fetch(origin+route);assert.equal(page.status,200);assert.ok(page.headers.get('content-security-policy').includes("frame-ancestors 'none'"));assert.ok(!(await page.text()).includes(auth));
 }
 const req=create(q),decision={id:req.id,pin:req.pin,op:'approve'};
 assert.equal((await send('/decision',auth,decision,'https://example.invalid')).status,403);
 assert.equal((await send('/decision',auth,decision,null)).status,403);
 assert.equal((await send('/decision',auth,decision)).status,200);
 assert.equal((await send('/decision',auth,decision)).status,409);
 const claim={engine:'blender'};
 assert.equal((await send('/native/claim',native,claim)).status,403);
 assert.equal((await send('/native/claim',auth,claim,null)).status,403);
 const job=await (await send('/native/claim',native,claim,null)).json();
 assert.equal((await send('/native/check',native,job,null)).status,200);
 assert.equal((await send('/native/result',native,{...job,result:{status:'applied',path:'blocked'}},null)).status,409);
 assert.equal((await send('/native/result',native,{...job,result:{status:'applied',created:3}},null)).status,200);
 const state=await (await send('/state',auth)).json();
 assert.equal(state.jobs[0].state,'review');assert(!JSON.stringify(state).includes(req.ticket));
 await panel.close();await assert.rejects(fs.access(path.join(q.folder,'studio61.json')));
});
test('two approved local MCP tools, pinned schema, changed tool, and removal',async t=>{
 let changed=false,calls=0;
 const srv=createServer(async(req,res)=>{
  if(req.method==='DELETE'){res.writeHead(204);res.end();return;}
  const data=[];for await(const b of req)data.push(b);const m=JSON.parse(Buffer.concat(data));
  if(m.id===undefined){res.writeHead(202);res.end();return;}
  const tool={_meta:{'origen/target':{project:'demo',instance:'one'}},name:'change_material',description:changed?'drift':'set',inputSchema:{type:'object',properties:{amount:{type:'integer'}},required:['amount'],additionalProperties:false}};
  let result;
  if(m.method==='initialize')result={protocolVersion:m.params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'fixture',version:'1'}};
  else if(m.method==='tools/list')result={tools:[tool,{...tool,name:'move_object'},{...tool,name:'execute_python'}]};
  else{calls++;assert.equal(m.params.arguments.amount,5);result={content:[{type:'text',text:'Done'}]};}
  res.writeHead(200,{'content-type':'application/json'});res.end(JSON.stringify({id:m.id,jsonrpc:'2.0',result}));
 });
 await new Promise(r=>srv.listen(0,'127.0.0.1',r));t.after(()=>{srv.closeAllConnections();srv.close();});
 const port=String(srv.address().port);const q=await setup(t);
 const list=await inventory(port);assert.equal(list.length,2);q.pair(port,list);
 const route=q.call('origen_editor_catalog',{}).info.tools[0].route;
 const enqueue=n=>q.call('origen_editor_request',{route,arguments:{amount:n}}).info;
 assert.throws(()=>enqueue('bad'));
 let x=enqueue(5);
 await assert.rejects(dispatch(q,x.id));assert.equal(calls,0);
 decide(q,x,'approve');await dispatch(q,x.id);assert.equal(calls,1);
 const result=q.overview()[0];assert.equal(result.result.editorText,'Done');
 assert.throws(()=>use(q,x.ticket,'collect'));decide(q,result,'release');assert.equal(use(q,x.ticket,'collect').result.editorText,'Done');
 x=enqueue(5);changed=true;decide(q,x,'approve');await dispatch(q,x.id);assert.equal(calls,1);assert.equal(q.overview()[0].result.status,'uncertain');
 x=enqueue(5);q.unpair(port);assert.equal(use(q,x.ticket,'status').state,'cancelled');assert.throws(()=>enqueue(5));
});
