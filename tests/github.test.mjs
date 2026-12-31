import test from 'node:test';
import assert from 'node:assert/strict';
import {tmpdir} from 'node:os';
import fs from 'node:fs/promises';
import path from 'node:path';
import {githubPlan,inspectRepository,validateLock,oneBin} from '../Origen_V64/Core/github64.mjs';
import {githubReviews} from '../Origen_V64/Core/github-review64.mjs';
import {ChatAccess} from '../Origen_V64/Core/chat64.mjs';
import {Studio} from '../Origen_V64/Core/studio61.mjs';
import {hubGroups,dispatchHub,removeHub,searchHub} from '../Origen_V64/Core/hub64.mjs';
import {ChatTurn} from '../Origen_V64/chat.mjs';
const repo='https://github.com/Example/Length-MCP';
const sha='d'.repeat(40),sri='sha512-'+Buffer.alloc(64,5).toString('base64');
const info={name:'@example/length',version:'2.1.0',integrity:sri};
const npm={...info,bin:{length:'./dist/app.js'},repository:{url:'git+'+repo+'.git'},dependencies:{'@modelcontextprotocol/sdk':'1'},dist:{integrity:sri}};
const pyproj='[project]\nname="length-mcp"\ndependencies=["mcp>=1"]\n[project.scripts]\nlength="app:main"';
const file=await fs.readFile(new URL('./hub-server.mjs',import.meta.url));
const asset='https://raw.githubusercontent.com/example/length-mcp/'+sha+'/';
function fixture(t,files,registry){
 const seen=[];
 t.mock.method(globalThis,'fetch',async (url,opts)=>{
  seen.push(url);assert.equal(opts.redirect,'error');assert.equal(opts.credentials,'omit');
  assert.ok(!opts.headers.authorization);
  if(url==='https://api.github.com/repos/example/length-mcp/commits/HEAD')return Response.json({sha});
  const value=url.startsWith(asset)?files[url.slice(asset.length)]:registry?.[url];
  if(value===undefined)return new Response('missing',{status:404});
  return Buffer.isBuffer(value)||typeof value==='string'?new Response(value):Response.json(value);
 });
 return seen;
}
async function queue(t){
 const folder=await fs.mkdtemp(path.join(tmpdir(),'origen-gh-test-'));
 const db=path.join(folder,'Queue');await fs.mkdir(db,{mode:0o700});
 const q=new Studio(db,{create:true}),reviews=githubReviews(q);
 t.after(async()=>{reviews.close();q.close();await fs.rm(folder,{recursive:true,force:true})});
 return {q,reviews,folder};
}
test('GitHub canonical root and fixed executable metadata only',()=>{
 const plan=githubPlan(repo);
 assert.equal(plan.repository,repo.toLowerCase());
 assert.equal(githubPlan(repo+'.git/').alias,plan.alias);
 for(const url of ['https://example.com/a/b',repo+'/tree/main',repo+'?x=1',repo+'#v2','http://github.com/a/b','https://github.com/owner/..'])assert.throws(()=>githubPlan(url));
 assert.throws(()=>oneBin({one:'a.js',two:'b.js'}));
 assert.throws(()=>oneBin('../file.js'));
});
test('Inspect public npm metadata without executing the package. Check exact version and integrity.',async t=>{
 const seen=fixture(t,{'package.json':npm},{'https://registry.npmjs.org/@example%2flength/latest':npm});
 const decision=await inspectRepository(repo,AbortSignal.timeout(5000));
 assert.equal(decision.info.format,'npm');
 assert.equal(decision.info.entry,'dist/app.js');
 assert.deepEqual(seen.slice(1,3),[asset+'origen.mcp.json',asset+'package.json']);
 const direct={version:info.version,integrity:sri,resolved:'https://registry.npmjs.org/@example/length/-/length-2.1.0.tgz'};
 const lock={packages:{'':{},['node_modules/'+info.name]:direct}};
 validateLock(lock,decision.info);
 direct.version='3.0.0';assert.throws(()=>validateLock(lock,decision.info));
});
test('No setup for unrelated package or unrecognized repository',async t=>{
 const replies={'package.json':npm};
 fixture(t,replies,{'https://registry.npmjs.org/@example%2flength/latest':{...npm,repository:'https://github.com/other/length'}});
 await assert.rejects(inspectRepository(repo),/link back/);
 delete replies['package.json'];
 await assert.rejects(inspectRepository(repo),/No supported/);
});
test('Standard Python metadata and PyPI universal wheel pinned to the same repo',async t=>{
 const wheel={packagetype:'bdist_wheel',filename:'length_mcp-1.0.0-py3-none-any.whl',digests:{sha256:'a'.repeat(64)}};
 wheel.url='https://files.pythonhosted.org/packages/ab/01/'+wheel.filename;
 fixture(t,{'pyproject.toml':pyproj},{'https://pypi.org/pypi/length-mcp/json':{info:{name:'length-mcp',version:'1.0.0',project_urls:{Source:repo}},urls:[wheel]}});
 const preview=await inspectRepository(repo);
 assert.equal(preview.info.entry,'app:main');assert.equal(preview.info.format,'PyPI');
 assert.ok(!JSON.stringify(preview.info).includes(preview.python));
});
test('ChatGPT HTTPS and tunnel requests only create a pending ticket. Cancelled reviews cannot install.',async t=>{
 const seen=fixture(t,{'origen.mcp.json':{schema:1,transport:'stdio',entry:'server.mjs'},'server.mjs':file});
 const {q,reviews}=await queue(t);
 const access=new ChatAccess(q);
 for(const mode of ['https','tunnel']){
  access.change({mode});
  assert.ok(access.list(mode).some(x=>x.name==='origen_github_connect'));
  const call=(name,args)=>access.call(mode,'origen_'+name,args);
  assert.throws(()=>call('github_connect',{repository:repo,command:'extra'}));
  const n=seen.length;
  const job=call('github_connect',{repository:repo});
  assert.equal(job.state,'pending');assert.equal(seen.length,n);
  assert.throws(()=>q.decide({...job,op:'approve'}));
  await reviews.inspect(job);
  const review=reviews.state()[job.id];
  assert.equal(review.info.commit,sha);
  assert.throws(()=>reviews.approve({...job,approval:'stale'}));
  call('studio_cancel',{ticket:job.ticket});
  assert.throws(()=>reviews.approve({...job,approval:review.approval}));
  assert.equal(hubGroups(q).length,0);
 }
});
test('Studio registers only after local review. Original task uses dynamic catalog. Removal persists.',async t=>{
 fixture(t,{'origen.mcp.json':{schema:1,transport:'stdio',entry:'server.mjs'},'server.mjs':file});
 const {q,reviews}=await queue(t);
 const access=new ChatAccess(q);access.change({mode:'https'});
 const call=(name,args)=>access.call('https','origen_'+name,args);
 const install=call('github_connect',{repository:repo});
 await reviews.inspect(install);
 await reviews.approve({...install,approval:reviews.state()[install.id].approval});
 const row=q.overview().find(r=>r.id===install.id);
 assert.equal(row.result.status,'connected');
 q.decide({id:row.id,op:'release',pin:row.resultPin});
 const {result}=call('studio_collect',{ticket:install.ticket});
 assert.equal(result.compatible,1000);
 assert.equal(JSON.stringify(result).includes('server.mjs'),false);
 const route=call('find_tools',{server:result.server,query:'convert_997'}).tools[0].route;
 const tool=call('request_tool',{route,arguments:{amount:3}});
 q.decide({...tool,op:'approve'});await dispatchHub(q,tool.id);
 const answer=q.overview().find(j=>j.id===tool.id);
 assert.ok(JSON.stringify(answer.result).includes('2991'));
 q.decide({id:tool.id,op:'release',pin:answer.resultPin});
 call('studio_collect',{ticket:tool.ticket});
 const duplicate=call('github_connect',{repository:repo});
 await reviews.inspect(duplicate);
 assert.match(reviews.state()[duplicate.id].error,/already/);
 assert.equal(hubGroups(q).length,1);
 removeHub(q,result.server);
 assert.equal(searchHub(q,{}).total,0);
});
test('Model can propose only an exact public GitHub link from this task',async()=>{
 let calls=0;
 const turn=new ChatTurn({call:async(name)=>{if(name==='find_tools')return {total:0,tools:[]};assert.equal(name,'github_connect');calls++;return {id:'one',engine:'github'};}});
 await turn.step({id:turn.s.id,op:'task',value:'Install '+repo+' then convert.'});
 const ask=repository=>turn.step({id:turn.s.id,op:'reply',value:JSON.stringify({turn:turn.s.id,request:{repository}})});
 await assert.rejects(ask(repo.slice(0,-3)));assert.equal(calls,0);
 await ask(repo);assert.equal(calls,1);assert.equal(turn.s.phase,'waiting');
});
test('Chat recognizes punctuation around one root URL and leaves subpaths and queries alone',async()=>{
 const calls=[];
 for(const value of ['Install '+repo+'.','Connect ('+repo+'), please.','Install '+repo+'!']){
  const turn=new ChatTurn({call:async(name,args)=>{calls.push(args.repository);return {engine:'github'};}});
  await turn.step({id:turn.s.id,op:'connect',value});
 }
 assert.deepEqual(calls,[repo,repo,repo]);
 for(const value of [repo+'/tree/main',repo+'?ref=1',repo+'#about','https://example.com/'+repo,repo+' '+repo]){
  const turn=new ChatTurn({call:async()=>calls.push('unexpected')});
  await assert.rejects(turn.step({id:turn.s.id,op:'connect',value}));
 }
 assert.equal(calls.length,3);
});
