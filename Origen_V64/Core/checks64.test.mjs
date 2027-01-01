import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {Studio} from './studio61.mjs';
import {Projects} from './continuity63.mjs';
import {Session,draftTurn,infer,configured,sessionMenu} from './session64.mjs';
import {hash} from './origen-mcp/src/policy.mjs';
const note={project:'bridge',summary:'Bridge',pending:['Add cube','Measure cube'],completed:[],decisions:[],revision:1};
const plan={engine:'unity',steps:[{op:'box',id:'Pylon'}]};
const choices=[{name:'Ollama',model:'small'},{name:'LM Studio',model:'med'},{name:'OpenAI',model:'external'}];
function fixture(t){
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'session64-'));
 const connect=()=>{
  const q=new Studio(dir,{create:!fs.existsSync(path.join(dir,'previews.sqlite'))});
  const p=new Projects(q);
  return {q,p,s:new Session(q,p)};
 };
 const a=connect();a.p.run(now=>a.p.checkpoint({...note,revision:0},now));
 const b=connect();
 t.after(()=>{a.q.close();b.q.close();fs.rmSync(dir,{recursive:true,force:true});});
 return {...a,b};
}
test('Resumed turn links one queued job across two processes and records a confirmed result once',t=>{
 const {q,p,s,b}=fixture(t);
 s.save(note,plan);assert.deepEqual(JSON.parse(b.s.entry(note).plan),plan);
 assert.throws(()=>b.s.queue(note,{...plan,engine:'blender'}));
 const id=b.s.queue(note,plan);
 assert.throws(()=>s.queue(note,plan));assert.equal(q.overview().length,1);
 const job=q.overview()[0];
 q.decide({...job,op:'approve'});const claim=q.claim('unity',id);
 const result={status:'applied',created:1};
 const receipt=q.complete(claim,result);
 assert.throws(()=>s.finish(note,id,hash(result)));
 q.decide({id,pin:receipt.resultPin,op:'release'});
 assert.equal(s.finish(note,id,hash(result)),2);
 assert.throws(()=>b.s.finish(note,id,hash(result)));
 const [next]=p.localProjects();
 assert.deepEqual(next.completed,['Add cube']);assert.deepEqual(next.pending,['Measure cube']);
 assert.deepEqual(b.s.context(next,'unity').confirmed,[plan]);
 assert.deepEqual(b.s.context(next,'unreal').confirmed,[]);
 assert.equal(q.overview()[0].state,'collected');
 p.forget('bridge',2);
 assert.equal(s.entry(note),undefined);
});
test('Stale checkpoint, pause and ambiguous execution never auto-resubmit',t=>{
 const {q,p,s}=fixture(t);
 s.save(note,plan);const id=s.queue(note,plan);
 q.decide({...q.overview()[0],op:'approve'});q.claim('unity',id);
 q.pause(true);assert.throws(()=>s.current(note));q.pause(false);
 assert.equal(q.overview()[0].state,'uncertain');assert.throws(()=>s.queue(note,plan));
 s.discard(note,s.entry(note));p.run(now=>p.checkpoint(note,now));
 assert.throws(()=>s.save(note,plan));assert.equal(q.overview().length,1);
});
test('One approved scene context survives offline and quota switches in three editors',async()=>{
 for(const engine of ['blender','unity','unreal']){
  const seq=[],context={notes:note,engine,confirmed:[]};
  const r=await draftTurn(context,choices,()=>true,async(x,m)=>{
   seq.push(x.name);assert.deepEqual(JSON.parse(m[1].content),context);
   return seq.length<3?{unavailable:seq.length===1?'offline':'429'}:{text:JSON.stringify({...plan,engine})};
  });
  assert.equal(r.plan.engine,engine);assert.equal(r.attempts.length,3);
 }
});
test('No fallback on wrong engine, invalid plan, stopped operator, timeout or authentication errors',async()=>{
 for(const reply of [()=>({text:'{}'}),()=>({text:JSON.stringify(plan)}),()=>{throw Error('timeout');},()=>infer(choices[0],[],async()=>new Response('',{status:401}))]){
  let n=0;await assert.rejects(draftTurn({engine:'blender'},choices,()=>true,()=>{n++;return reply();}));
  assert.equal(n,1);
 }
 let i=0;await assert.rejects(draftTurn({engine:'blender'},choices,()=>i<1,()=>{i++;return {unavailable:'503'};}));
 assert.equal(i,1);
});
test('Provider transports use fixed endpoints, isolated keys and compatible response shapes',async()=>{
 const env={};
 for(const prefix of ['OPENAI','ANTHROPIC','GEMINI']){
  env['ORIGEN_'+prefix+'_MODEL']='sample';env['ORIGEN_'+prefix+'_KEY']='fixture-'+prefix;
 }
 assert.deepEqual(configured({}),[]);assert.equal(configured(env).length,3);
 for(const pick of [...choices.slice(0,2),...configured(env)]){
  const a=await infer(pick,[{role:'system',content:'json'},{role:'user',content:'data'}],async(url,opts)=>{
   const host=new URL(url).hostname;
   const expected={OpenAI:'api.openai.com',Gemini:'generativelanguage.googleapis.com',Anthropic:'api.anthropic.com'};
   assert.equal(host,expected[pick.name]||'127.0.0.1');
   assert.equal(opts.redirect,'error');assert.ok(!opts.body.includes('fixture-'));
   const values=JSON.stringify(opts.headers).match(/fixture-[A-Z]+/g)||[];
   assert.deepEqual(values,expected[pick.name]?['fixture-'+pick.name.toUpperCase()]:[]);
   const content=JSON.stringify(plan);
   return Response.json(pick.name==='Ollama'?{done:true,message:{content}}:pick.name==='Anthropic'?{stop_reason:'end_turn',content:[{type:'text',text:content}]}:{choices:[{finish_reason:'stop',message:{content}}]});
  },env);
  assert.deepEqual(JSON.parse(a.text),plan);
 }
});
test('Terminal creates a project, keeps a draft, then resumes without another provider call',async t=>{
 const {q,p}=fixture(t);
 const answers=['N','arch','Arch model','Add pylon','SAVE','unity','1','PLAN','KEEP','','1','QUEUE',''];
 let n=0;
 const open=()=>sessionMenu(q,p,async()=>answers.shift(),async()=>[choices[0]],async()=>{n++;return {text:JSON.stringify(plan)};});
 await open();assert.equal(q.overview().length,0);await open();
 assert.equal(q.overview().length,1);assert.equal(n,1);assert.equal(answers.length,0);
});
import {normalize,expand} from './studio61.mjs';
test('Grid and circular formations map to native up axes without leaking layout fields',t=>{
 const {q}=fixture(t);
 for(const engine of ['blender','unity','unreal']){
  const args={engine,steps:[{op:'box',id:'Post',copies:4,radius_mm:2000},{op:'box',id:'Row',copies:6,columns:3,step_mm:[100,0,0],row_step_mm:[0,0,200]}]};
  const {info}=q.call('origen_scene_request',args);
  q.decide({...info,op:'approve'});
  const job=q.claim(engine);
  assert.deepEqual(job.plan.steps[1],{op:'box',id:'Post_2',position_mm:engine==='unity'?[0,0,2000]:[0,2000,0]});
  assert.deepEqual(job.plan.steps[9],{op:'box',id:'Row_6',position_mm:[200,0,200]});
  q.complete(job,{status:'applied',created:10});
 }
});
test('Layout validation rejects colliding, undersized, degenerate or out-of-range arrays',()=>{
 const line={op:'box',id:'Post',copies:6,step_mm:[500,0,0]};
 for(const s of [{...line,columns:3,row_step_mm:[100,0,0]}, {...line,columns:8,row_step_mm:[0,0,100]},
  {...line,start_deg:90},{...line,radius_mm:50},{op:'box',id:'Y',copies:32,radius_mm:1},
  {...line,columns:3,row_step_mm:[0,2000,0],position_mm:[0,999990,0]}])
  assert.throws(()=>normalize({engine:'unity',steps:[s]}));
});
test('Local face workflow dispatch requires explicit action and correct editor',t=>{
 const {q}=fixture(t);
 for(const action of ['identity_progress','prepare_identity','expression_copy']){
  assert.equal(q.call('origen_metahuman_request',{action}).info.engine,action==='expression_copy'?'blender':'unreal');
  assert.throws(()=>q.call('origen_metahuman_request',{action,name:'ignore'}));
 }
});
import {ChatAccess} from './chat64.mjs';
import {launchArgs} from './link64.mjs';
test('Connected ChatGPT tools, one reviewed checkpoint and a transport-specific ticket',t=>{
 const {q,p}=fixture(t),chat=new ChatAccess(q);
 assert.deepEqual(chat.list('tunnel').map(t=>t.name),['origen_ping','origen_studio_capabilities']);
 chat.change({mode:'tunnel',checkpoint:note,remember:true});
 assert.equal(chat.call('tunnel','origen_resume',{}).checkpoint.summary,'Bridge');
 assert.throws(()=>chat.call('https','origen_resume',{}));
 assert.throws(()=>chat.call('tunnel','origen_scene_request',{...plan,engine:'unknown'}));
 assert.ok(chat.list('tunnel').some(x=>x.name==='origen_metahuman_request'));
 const job=chat.call('tunnel','origen_scene_request',plan);
 assert.throws(()=>q.call('origen_studio_status',{ticket:job.ticket}));
 assert.equal(chat.call('tunnel','origen_studio_status',{ticket:job.ticket}).state,'pending');
 q.tx(()=>chat.revoke());assert.equal(q.overview()[0].state,'cancelled');
 assert.ok(chat.resume());assert.throws(()=>chat.call('tunnel','origen_resume',{}));
 assert.equal(chat.call('tunnel','origen_ping',{}).enabled,true);
 q.pause(true);q.pause(false);assert.equal(chat.resume(),false);
});
test('Manual paste mode validates, binds to review and never auto-applies a scene',t=>{
 const {q}=fixture(t),chat=new ChatAccess(q);
 chat.change({mode:'paste'});
 const text=JSON.stringify(plan);
 const {pin}=chat.manual(text,false);
 assert.throws(()=>chat.manual(text.replace('Pylon','Another'),true,pin));
 assert.throws(()=>chat.manual('{"action":"unknown"}',false));
 assert.throws(()=>chat.manual('{"engine":"unity","steps":[{"op":"script","id":"Z"}]}',false));
 assert.equal(q.overview().length,0);
 const job=chat.manual(text,true,pin);assert.equal(job.state,'pending');
 assert.equal(job.ticket,undefined);assert.throws(()=>q.claim('unity'));
 chat.change({mode:'off'});assert.equal(q.overview()[0].state,'cancelled');
});
test('Private tunnel profile uses fixed stdio command with no key in argv',()=>{
 const args=launchArgs({core:'/tmp/private user/Core'},'tunnel_01234567');
 assert.ok(args.at(-1).endsWith('"/tmp/private user/Core/chatgpt64.mjs"'));
 assert.equal(args.includes('origen64'),true);
 assert.throws(()=>launchArgs({core:'/tmp/test'},'not a tunnel id'));
});
import {createServer} from 'node:http';
import {once} from 'node:events';
import {discoverHub,registerHub,removeHub,searchHub,dispatchHub,definition} from './hub64.mjs';
async function sampleHub(t,alias){
 const info={calls:0,title:'Convert an amount to a doubled value'};
 const listener=createServer(async(req,res)=>{
  if(req.method==='DELETE'){res.writeHead(204).end();return;}
  let raw='';for await(const part of req)raw+=part;
  const {id,method,params}=JSON.parse(raw);
  if(id===undefined){res.writeHead(202).end();return;}
  let result;
  if(method==='initialize')result={protocolVersion:params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'units',version:'1'}};
  else if(method==='tools/list'){
   result={tools:Array.from({length:7},(_,i)=>({name:'double_'+i,description:info.title,inputSchema:{type:'object',properties:{value:{type:'integer'}},required:['value'],additionalProperties:false}}))};
  }else{info.calls++;result={content:[{type:'text',text:String(2*params.arguments.value)}]};}
  res.writeHead(200,{'content-type':'application/json'}).end(JSON.stringify({jsonrpc:'2.0',id,result}));
 });
 listener.listen(0,'127.0.0.1');await once(listener,'listening');t.after(()=>{listener.closeAllConnections();listener.close();});
 info.scan=await discoverHub({id:alias,url:'http://127.0.0.1:'+listener.address().port+'/mcp'});return info;
}
test('Shared ChatGPT and local agent hub handles duplicate tool names, live additions, pages and exact calls',async t=>{
 const {q}=fixture(t),chat=new ChatAccess(q);
 const a=await sampleHub(t,'math'),b=await sampleHub(t,'other');
 chat.change({mode:'tunnel'});
 const search=args=>chat.call('tunnel','origen_find_tools',args);
 assert.equal(search({}).total,0);
 registerHub(q,a.scan);
 const first=search({});assert.equal(first.total,7);assert.equal(first.next,4);
 assert.equal(search({offset:first.next}).tools.length,3);
 registerHub(q,b.scan);
 const local=q.call('origen_find_tools',{query:'double_0'}).info;
 assert.equal(local.total,2);
 assert.equal(search({server:'other'}).total,7);
 assert.equal(search({}).total,14);
 assert.deepEqual(search({query:'double_0'}),local);
 const ask=(route,value)=>chat.call('tunnel','origen_request_tool',{route,arguments:{value}});
 const alt=ask(local.tools.find(x=>x.server==='other').route,5);
 assert.equal(q.find(alt.id).state,'pending');
 chat.call('tunnel','origen_studio_cancel',{ticket:alt.ticket});
 const r=first.tools[0].route;
 assert.throws(()=>ask(r,'evil'));const j=ask(r,21);
 assert.equal(a.calls,0);assert.equal(b.calls,0);
 q.decide({...j,op:'approve'});await dispatchHub(q,j.id);
 const row=q.overview()[0];assert.equal(row.result.editorText,'42');
 q.decide({id:j.id,pin:row.resultPin,op:'release'});
 const get=()=>chat.call('tunnel','origen_studio_collect',{ticket:j.ticket});
 assert.equal(get().result.editorText,'42');assert.throws(get);
 const changed=ask(r,10);a.title='Different contract';q.decide({...changed,op:'approve'});await dispatchHub(q,changed.id);
 assert.equal(q.overview()[0].result.status,'uncertain');assert.equal(a.calls,1);
 // The changed contract produced an unreviewed result. Require an explicit
 // decision before accepting the next request on this direct connection.
 assert.equal(q.find(changed.id).state,'review');
 assert.throws(()=>ask(r,15));
 assert.equal(a.calls,1);
 q.decide({id:changed.id,pin:changed.pin,op:'deny'});
 assert.equal(q.find(changed.id).state,'cancelled');
 const pending=ask(r,15);removeHub(q,'math');assert.equal(q.find(pending.id).state,'cancelled');
 assert.throws(()=>ask(r,10));assert.equal(b.calls,0);
 assert.equal(search({}).total,7);
 const other=ask(search({}).tools[0].route,10);
 q.decide({...other,op:'approve'});await dispatchHub(q,other.id);
 assert.equal(b.calls,1);assert.equal(q.overview()[0].result.editorText,'20');
});
test('A real stdio MCP subprocess runs only the exact approved request, then rejects script drift',async t=>{
 const {q}=fixture(t);
 const file=path.join(q.folder,'sample.mjs');
 fs.writeFileSync(file,`import {createInterface} from 'node:readline';
 for await(const line of createInterface({input:process.stdin})){
  const {id,params,method}=JSON.parse(line);if(id===undefined)continue;
  const result=method==='initialize'?{protocolVersion:params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'music-free-calculator',version:'1'}}:
   method==='tools/list'?{tools:[{name:'add_tax',inputSchema:{type:'object',properties:{net:{type:'number'}},required:['net']}}]}:
   {content:[{type:'text',text:String(params.arguments.net*1.2)}]};
  console.log(JSON.stringify({jsonrpc:'2.0',id,result}));
 }`);
 const scan=await discoverHub({id:'billing',command:process.execPath,args:[file]});
 registerHub(q,scan);
 const route=searchHub(q,{query:'billing'}).tools[0].route;
 const run=async()=>{
  const j=q.call('origen_request_tool',{route,arguments:{net:100}}).info;
  q.decide({...j,op:'approve'});await dispatchHub(q,j.id);return q.overview()[0].result;
 };
 assert.equal((await run()).editorText,'120');
 fs.appendFileSync(file,'\n// changed');
 assert.equal((await run()).status,'uncertain');
});
test('Remote endpoints require HTTPS and scoped environment references',()=>{
 for(const x of [{url:'http://server.example/mcp'},{url:'https://server.example/mcp?key=x'},
  {url:'https://server.example/mcp',tokenEnv:'CONTROL_PLANE_API_KEY'},
  {command:'relative',args:[]},{command:'/bin/sh',args:['-c','echo test']}])
  assert.throws(()=>definition({id:'remote',...x}));
 assert.equal(definition({id:'example',url:'https://server.example/mcp',tokenEnv:'HUB_EXAMPLE'}).transport,'http');
});
