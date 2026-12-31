import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import {tmpdir} from 'node:os';
import fs from 'node:fs/promises';
import {registerClaude} from '../Origen_V64/clients.mjs';
import {workerConfig} from '../Origen_V64/cloud.mjs';
import worker from '../Origen_V64/worker.mjs';
const home=async t=>{
 const base=await fs.mkdtemp(path.join(tmpdir(),'origen-claude-'));
 t.after(()=>fs.rm(base,{recursive:true,force:true}));
 return [base,path.join(base,'claude_desktop_config.json')];
};
const accept=async()=>'ADD';
const target=path.resolve('Origen_V64/Core/desktop64.mjs');
test('Claude configuration merges once and preserves the original backup',async t=>{
 const [dir,file]=await home(t);
 const old={mcpServers:{existing:{command:'existing'}},example:true};
 const before=JSON.stringify(old);
 await fs.writeFile(file,before,{mode:0o600});
 assert.equal(await registerClaude(dir,target,accept),'added');
 const added=JSON.parse(await fs.readFile(file,'utf8'));
 assert.deepEqual(added.mcpServers['origen-v64'],{command:process.execPath,args:[target]});
 assert.deepEqual(added.mcpServers.existing,old.mcpServers.existing);
 assert.equal(added.example,true);
 assert.equal(await registerClaude(dir,target,()=>assert.fail('duplicate prompt')),'unchanged');
 const bak=(await fs.readdir(dir)).filter(n=>n.endsWith('.bak'));
 assert.equal(bak.length,1);
 assert.equal(await fs.readFile(path.join(dir,bak[0]),'utf8'),before);
});
test('settings cancellation, new file, conflict, malformed file and concurrent change',async t=>{
 const [dir,file]=await home(t);
 assert.equal(await registerClaude(dir,target,async()=>''),'cancelled');
 assert.deepEqual(await fs.readdir(dir),[]);
 assert.equal(await registerClaude(dir,target,accept),'added');
 await assert.rejects(registerClaude(dir,target+'-another',accept));
 await fs.writeFile(file,'{');
 await assert.rejects(registerClaude(dir,target,accept));
 assert.equal(await fs.readFile(file,'utf8'),'{');
 await fs.writeFile(file,'{}');
 await assert.rejects(registerClaude(dir,target,async()=>{await fs.writeFile(file,'{"changed":true}');return 'ADD';}));
 assert.deepEqual(JSON.parse(await fs.readFile(file,'utf8')),{changed:true});
});
const origin='https://origen.example.workers.dev';
test('fixed host config, VPC bound, no remote discovery URL',()=>{
 const c=workerConfig(origin.slice(8),'a'.repeat(32));
 assert.equal(c.vars.ORIGEN_PUBLIC_URL,origin);
 assert.equal(c.vpc_services[0].binding,'ORIGEN_OWNER');
 assert.throws(()=>workerConfig('a.trycloudflare.com','a'.repeat(32)));
 assert.throws(()=>workerConfig(origin.slice(8),'invalid'));
});
test('mock service binding receives only MCP and OAuth requests with the expected public host',async()=>{
 const seen=[];
 const env={ORIGEN_PUBLIC_URL:origin,ORIGEN_OWNER:{fetch:async request=>{
  seen.push(request);return new Response('pass',{status:200});
 }}};
 const routes=['/mcp','/authorize','/consent','/token','/register','/auth/callback','/.well-known/oauth-authorization-server','/.well-known/oauth-protected-resource/mcp'];
 for(const route of routes){
  const isPost=['/token','/register','/mcp'].includes(route);
  const resp=await worker.fetch(new Request(origin+route,isPost?{method:'POST',body:'{}'}:{}),env);
  assert.equal(resp.status,200);
  assert.equal(resp.headers.get('Cache-Control'),'no-store');
  const req=seen.at(-1);
  assert.equal(req.url,origin.replace('https:','http:')+route);
  assert.equal(req.redirect,'manual');
  if(isPost)assert.equal(await req.text(),'{}');
 }
 for(const url of [origin+'/',origin+'/state',origin+'/decision',origin+'/studio.js',origin+'/chat-settings','https://other.example.workers.dev/mcp']){
  assert.ok((await worker.fetch(new Request(url),env)).status>=400);
 }
 assert.equal(seen.length,routes.length);
});

import {cloudModel} from '../Origen_V64/model.mjs';
import {ChatTurn} from '../Origen_V64/chat.mjs';
for(const [model,name,host,body] of [
 ['gpt-test','OPENAI_API_KEY','api.openai.com',{status:'completed',output:[{type:'message',content:[{type:'output_text',text:'ok'}]}]}],
 ['gemini-test','GEMINI_API_KEY','generativelanguage.googleapis.com',{candidates:[{finishReason:'STOP',content:{parts:[{text:'ok'}]}}]}],
 ['claude-test','ANTHROPIC_API_KEY','api.anthropic.com',{stop_reason:'end_turn',content:[{type:'text',text:'ok'}]}]
]){
 test('Explicit '+model+' API call uses only the intended endpoint and no redirects',async()=>{
  const secret='test-value-only';
  let n=0;
  const api=cloudModel(model,{[name]:secret},async (url,init)=>{
   assert.equal(new URL(url).hostname,host);
   assert.equal(new URL(url).protocol,'https:');
   assert.equal(init.redirect,'error');
   assert.ok(!url.includes(secret)&&!init.body.includes(secret));
   assert.ok(JSON.stringify(init.headers).includes(secret));
   assert.ok(init.body.includes('reviewed'));
   n++;return Response.json(body);
  });
  assert.equal(n,0);
  assert.deepEqual(await api.generate('reviewed'),{answer:'ok'});
  assert.equal(n,1);
  assert.throws(()=>cloudModel(model,{}));
  assert.throws(()=>cloudModel(model+'/long/path',{}));
 });
}
test('Manual mode never sends. A 429 retires that turn with no retry or tool dispatch.',async()=>{
 const hub={async call(name){assert.equal(name,'find_tools');return {total:0,tools:[]};}};
 let count=0;
 const turn=new ChatTurn(hub);
 await turn.step({id:turn.s.id,op:'task',value:'test'});
 const req={id:turn.s.id,op:'generate',value:turn.s.text};
 await assert.rejects(turn.step(req));
 turn.model=cloudModel('gpt-test',{OPENAI_API_KEY:'fake-test-only'},async()=>{
  count++;return new Response('ignored',{status:429});
 });
 await assert.rejects(turn.step({...req,value:'changed'}));
 assert.equal(count,0);
 await turn.step(req);
 assert.match(turn.s.notice,/limit reached/);
 assert.equal(turn.s.phase,'ask');
 assert.notEqual(turn.s.id,req.id);
 await assert.rejects(turn.step(req));
 assert.equal(count,1);
});
