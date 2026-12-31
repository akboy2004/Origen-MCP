import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {promisify} from 'node:util';
import {execFile} from 'node:child_process';
import fs from 'node:fs/promises';
import {change,register,exportsOnly} from './connect.mjs';
import {config,discover,options} from './pair.mjs';
import {bindProject} from './origen-mcp/src/project.mjs';
import {Gateway} from './origen-mcp/src/gateway.mjs';
import {startOperation,finishOperation,readOperation,listOperations} from './origen-mcp/src/execution-journal.mjs';
import {resolveStep} from './origen-mcp/src/bindings.mjs';
import {Stdio,PROTOCOLS} from './origen-mcp/src/rpc.mjs';
const rel=n=>fileURLToPath(new URL(n,import.meta.url));
async function temp(t){
 const d=await fs.mkdtemp(join(await fs.realpath(tmpdir()),'origen 55-'));
 t.after(()=>fs.rm(d,{force:true,recursive:true}));return d;
}
async function project(t){
 const d=await temp(t),root=join(d,'game');
 for(const sub of ['Assets','ProjectSettings'])await fs.mkdir(join(root,sub),{recursive:true});
 await fs.writeFile(join(root,'ProjectSettings','ProjectVersion.txt'),'test');
 return bindProject(root,'read',join(d,'settings/config.json'));
}
const meta={server:'mock',route:'inspect_01',mode:'read',fingerprint:'a'.repeat(64)};
const pair=['--paired','8767','get_status',meta.fingerprint];
test('preserve CRLF, UTF8 and reversible pairing',()=>{
 const base='# अक्षय\r\n[mcp_servers.old]\r\ncommand = "old"';
 const first=change(base).next;
 assert.equal(change(first).next,first);
 const second=change(first,false,pair).next;
 assert.ok(second.includes('--paired'));
 assert.equal(change(second,false,pair).next,second);
 assert.equal(change(second,true).next,base);
 assert.throws(()=>change(second,false,[...pair.slice(0,-1),'b'.repeat(64)]));
 assert.throws(()=>change(first+'# user edit',true));
});
test('ambiguous TOML and different owners are refused',()=>{
 for(const s of ['[mcp_servers.origen-v55]','mcp_servers = {}','s = """abc"""','mcp_servers."orig\\u0065n-v55".command = "x"'])assert.throws(()=>change(s));
});
test('fresh installation, backup and removal are scoped to a private home',async t=>{
 const d=join(await temp(t),'client'),file=join(d,'config.toml');
 assert.equal((await register(d)).state,'registered');
 const actual=await fs.readFile(file);
 assert.equal((await register(d)).state,'already registered');
 const res=await register(d,true);
 assert.deepEqual(await fs.readFile(res.backup),actual);
 assert.equal(await fs.readFile(file,'utf8'),'');
 assert.equal((await register(d,true)).state,'absent');
});
test('refuses links, existing lock and edited entries',async t=>{
 const d=await temp(t),target=join(d,'real'),file=join(d,'config.toml');
 await fs.writeFile(target,'keep');
 await fs.link(target,file);
 await assert.rejects(register(d));await fs.unlink(file);
 if(process.platform!=='win32'){await fs.symlink(target,file);await assert.rejects(register(d));await fs.unlink(file);}
 await fs.writeFile(join(d,'.origen-v55.lock'),'mine');
 await assert.rejects(register(d));assert.equal(await fs.readFile(target,'utf8'),'keep');
});
test('five separate exports, no overwrite or implicit registration',async t=>{
 const d=join(await temp(t),'snippets');await exportsOnly(d);
 assert.equal((await fs.readdir(d)).length,5);
 assert.equal(JSON.parse(await fs.readFile(join(d,'vscode.json'))).servers['origen-v55'].args[0],rel('local-v55.mjs'));
 await assert.rejects(exportsOnly(d));
});
test('pairing: only explicit local port, one known diagnostic, full pin',()=>{
 for(const p of ['443','8767/path','10000?','1000@host','01234','65536','http://127.0.0.1:8000'])assert.throws(()=>config(p));
 assert.throws(()=>config('8000','delete',meta.fingerprint));
 assert.throws(()=>options([...pair,'extra']));
 assert.throws(()=>options([...pair.slice(0,3),'bad']));
 assert.deepEqual(options([]),{servers:[]});
});
test('real loopback discovery, actual stdio client, one permitted status tool and changed definition denied',async t=>{
 let calls=0,drift=false;
 const server=createServer(async(req,res)=>{
  const chunks=[];for await(const chunk of req)chunks.push(chunk);
  const msg=JSON.parse(Buffer.concat(chunks));
  assert.equal(req.url,'/mcp');assert.equal(req.headers.authorization,undefined);
  if(msg.id===undefined){res.writeHead(202);res.end();return;}
  const get={name:'get_status',description:drift?'different':'status',inputSchema:{type:'object'},annotations:{readOnlyHint:true}};
  let result;
  if(msg.method==='initialize')result={capabilities:{tools:{}},protocolVersion:msg.params.protocolVersion,serverInfo:{name:'fixture',version:'1'}};
  else if(msg.method==='tools/list')result={tools:[get,{...get,name:'edit'},{...get,name:'get_scene_info',annotations:{}},{...get,name:'ping',inputSchema:{type:'object',required:['private']}}]};
  else {assert.equal(msg.method,'tools/call');assert.equal(msg.params.name,'get_status');assert.deepEqual(msg.params.arguments,{});calls++;result={content:[{type:'text',text:'connected'}]};}
  res.writeHead(200,{'content-type':'application/json'});res.end(JSON.stringify({jsonrpc:'2.0',id:msg.id,result}));
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));t.after(()=>{server.closeAllConnections();server.close();});
 const port=String(server.address().port);
 const exposed=await discover(port);
 assert.equal(exposed.length,1);assert.equal(calls,0);
 const {tool,pin}=exposed[0];
 const c=new Stdio({command:process.execPath,args:[rel('local-v55.mjs'),'--paired',port,tool,pin]},()=>{});
 t.after(()=>c.close());
 await c.request('initialize',{protocolVersion:PROTOCOLS[0],capabilities:{},clientInfo:{name:'test',version:'1'}});
 c.notify('notifications/initialized');
 const list=async()=> (await c.request('tools/list',{})).tools;
 const all=await list();assert.equal(all.length,5);
 const route=all.find(x=>x.name.startsWith('editor__'));
 const call=args=>c.request('tools/call',{name:route.name,arguments:args});
 await assert.rejects(call({bad:true}));assert.equal(calls,0);
 assert.equal((await call({})).content[0].text,'connected');assert.equal(calls,1);
 drift=true;assert.ok((await call({})).isError);assert.equal(calls,1);assert.equal((await list()).length,4);
});
test('reject orphan completion, invalid metadata, repeated or backdated finish',async t=>{
 const p=await project(t);
 await assert.rejects(finishOperation(p,'0'.repeat(32),'result-returned'));
 await assert.rejects(startOperation(p,{...meta,mode:'write'}));
 const id=await startOperation(p,meta);
 await assert.rejects(finishOperation(p,id,'ok'));
 await finishOperation(p,id,'result-returned');
 await assert.rejects(finishOperation(p,id,'rpc-error'));
 const path=join(p.backups,'operation-'+id+'-end.json');
 const original=JSON.parse(await fs.readFile(path));
 for(const bad of [{...original,state:'ok'},{...original,extra:'unsafe'},{...original,time:'1970-01-01T00:00:00.000Z'},{...original,time:'2001'}]){
  await fs.writeFile(path,JSON.stringify(bad)+'\n');await assert.rejects(readOperation(p,id));
 }
 await fs.writeFile(path,JSON.stringify(original).replace('{"version":','{"version":1,"version":')+'\n');
 await assert.rejects(readOperation(p,id));
 assert.equal((await listOperations(p)).partial,true);
});
test('orphan end prevents clean recovery report',async t=>{
 const p=await project(t);
 await fs.writeFile(join(p.backups,'operation-'+'1'.repeat(32)+'-end.json'),'{}');
 const report=await listOperations(p);
 assert.equal(report.unreadable,1);assert.ok(report.partial);
 await assert.rejects(startOperation(p,meta));
});
test('process exits immediately after a durable start, no dispatch on restart',async t=>{
 const p=await project(t);
 const code="import {startOperation} from './origen-mcp/src/execution-journal.mjs';await startOperation(...JSON.parse(process.argv[1]));process.exit(27);";
 await assert.rejects(promisify(execFile)(process.execPath,['--input-type=module','-e',code,JSON.stringify([p,meta])],{cwd:rel('./')}),e=>e.code===27);
 const r=await listOperations(p);assert.equal(r.records.length,1);
 assert.equal(r.records[0].state,'pending-or-interrupted');assert.equal(r.records[0].finishedAt,null);
});
const binding={fromStep:1,source:['objectId'],target:['value','id']};
const step={arguments:{code:'inspect',value:{id:1}},bindings:[binding]};
test('reject arbitrary paths, unsupported scalar types, missing results and control characters',()=>{
 const results=[{structuredContent:{objectId:42}}];
 for(const b of [{fromStep:2},{source:['constructor']},{target:['value','other']},{source:['unknown']},{target:['code']}]){
  assert.throws(()=>resolveStep({...step,bindings:[{...binding,...b}]},results));
 }
 for(const value of [{},[],NaN,Infinity,null,Number.MAX_SAFE_INTEGER+1])assert.throws(()=>resolveStep(step,[{structuredContent:{objectId:value}}]));
 for(const value of ['a'.repeat(513),'\u202etext','\u001b','a\nb'])assert.throws(()=>resolveStep({...step,bindings:[{...binding,target:['code']}]},[{structuredContent:{objectId:value}}]));
 assert.throws(()=>resolveStep({...step,bindings:[binding,binding]},results));
 assert.throws(()=>resolveStep(step,[{...results[0],isError:true}]));
 assert.equal(resolveStep(step,results).arguments.value.id,42);
 assert.equal(step.arguments.value.id,1);
});
async function chained(t){
 const servers=['source','target'].map(id=>({id,enabled:true,transport:'stdio',command:process.execPath,args:[rel('origen-mcp/tests/engine-fixture.mjs'),'ok'],tools:{inspect_scene:'read',edit_scene:'approve'},pins:{}}));
 const probe=new Gateway({servers});
 try{await probe.discover();for(const s of probe.status())for(const x of s.tools)if(x.upstream!=='denied_scene')servers.find(u=>s.id===u.id).pins[x.upstream]=x.fingerprint;}finally{probe.close();}
 const p=await project(t);
 const g=new Gateway({servers,project:p,executionJournal:true});
 const old=process.env.ORIGEN_REVIEWED_BATCH;
 process.env.ORIGEN_REVIEWED_BATCH='1';
 t.after(()=>{g.close();if(old===undefined)delete process.env.ORIGEN_REVIEWED_BATCH;else process.env.ORIGEN_REVIEWED_BATCH=old;});
 await g.discover();
 const steps=g.status().map((s,i)=>{
  const route=s.tools.find(x=>x.upstream===(i?'edit_scene':'inspect_scene'));
  return {server:s.id,name:route.name,expectedFingerprint:route.fingerprint,arguments:structuredClone(step.arguments),...(i?{bindings:[binding]}:{})};
 });
 return {g,p,steps};
}
test('chaining complete across two processes: plan, resolved values and independent edit review',async t=>{
 const {g,p,steps}=await chained(t);
 const seen=[];
 g.approvals.request=async(name,details)=>{seen.push(name);if(name!=='engine/batch')assert.equal((details.arguments??details).value.id,42);return true;};
 const result=await g.call('origen_engine_batch',{steps});
 assert.equal(result.structuredContent.status,'complete');
 assert.equal(result.structuredContent.results[1].structuredContent.argumentsReceived.value.id,42);
 assert.equal(result.content.filter(b=>b.type==='image').length,2);
 assert.deepEqual(seen,['engine/batch','engine/resolved-step','target/edit_scene']);
 assert.equal((await listOperations(p)).records.length,2);
});
for(const mode of ['deny','missing','abort','wrong fingerprint','future'])test('stop at '+mode+' without sending a dependent edit',async t=>{
 const {g,p,steps}=await chained(t);
 const ctrl=new AbortController();
 if(mode==='missing')steps[1].bindings=[{...binding,source:['missing']}];
 if(mode==='wrong fingerprint')steps[1].expectedFingerprint='0'.repeat(64);
 if(mode==='future')steps[1].bindings=[{...binding,fromStep:2}];
 g.approvals.request=async name=>{if(name==='engine/resolved-step'){if(mode==='abort')ctrl.abort();if(mode==='deny')return false;}return true;};
 const result=await g.call('origen_engine_batch',{steps},ctrl.signal);
 assert.ok(result.isError);
 const records=(await listOperations(p)).records;
 assert.ok(records.every(r=>r.server==='source'));assert.equal(records.length,['future','wrong fingerprint'].includes(mode)?0:1);
});
import {remoteHelp} from './remote-help.mjs';
test('owner help never echoes credentials or malformed origin',()=>{
 const env={ORIGEN_GITHUB_CLIENT_SECRET:'DO-NOT-PRINT',ORIGEN_AUDIT_KEY:'key-private'};
 for(const url of ['https://secret@host.com','https://host.com/?key=secret','https://127.0.0.1','https://host.com:88','https://host.com/','http://host.com','https://abc.invalid']){
  const text=remoteHelp({...env,ORIGEN_PUBLIC_URL:url});
  assert.ok(!text.includes('secret@')&&!text.includes('DO-NOT-PRINT')&&!text.includes('key-private')&&!text.includes(url));
  assert.match(text,/is invalid/);
 }
 assert.match(remoteHelp({...env,ORIGEN_PUBLIC_URL:'https://approved.example.org'}),/approved\.example\.org\/mcp/);
});
