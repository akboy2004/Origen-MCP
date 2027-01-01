import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {Studio} from './studio61.mjs';
import {Projects} from './continuity63.mjs';
const slug='transit';
const sample={summary:'Three gates in Blender',completed:['Added deck'],pending:['Check clearances','Review paint'],decisions:['Use orange']};
function fixture(t){
 let now=Date.now();
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'orig63-'));
 const q=new Studio(dir,{create:true,now:()=>now});
 const q2=new Studio(dir,{now:()=>now});
 t.after(()=>{q.close();q2.close();fs.rmSync(dir,{recursive:true,force:true});});
 const admin=new Projects(q);
 const session=s=>{
  const p=new Projects(s);
  return (op,fields={})=>p.call('origen_project_'+op,{project:slug,...fields});
 };
 const a=session(q),b=session(q2),c=session(q);
 const approve=({code},op='open')=>admin.decide({code,op});
 const enter=x=>approve(x('open',{client:'test'}));
 const save=(x,revision=0)=>approve(x('save',{revision,...sample}),'save');
 return {admin,q,a,b,c,enter,approve,save,tick:n=>now+=n};
}
test('Client B continues at the first unfinished step. Matching labels give no rights to C',t=>{
 const {a,b,c,enter,save,admin,approve}=fixture(t);
 enter(a);save(a);assert.equal(a('read').revision,1);
 const request=b('open',{client:'test'});
 assert.equal(b('read').state,'pending');assert.throws(()=>c('read'));
 approve(request);assert.equal(b('read').next,'Check clearances');
 assert.throws(()=>a('history'));assert.throws(()=>c('save',{revision:1,...sample}));
 assert.throws(()=>approve(request));
 const g=admin.overview().active[0];admin.decide({op:'revoke',code:g.grantId});
 assert.throws(()=>b('read'));assert.equal(admin.localProjects()[0].revision,1);
});
test('Changed review expires and a fresh session sees only the granted revision',t=>{
 const {a,b,enter,save,approve,admin}=fixture(t);enter(a);save(a);
 const request=b('open',{client:'second'});save(a,1);assert.throws(()=>approve(request));
 assert.equal(admin.overview().requests[0].stale,true);approve(request,'deny');
 enter(b);assert.equal(b('history').revisions.length,1);
 assert.throws(()=>b('save',{...sample,revision:1}));
 b('close');assert.throws(()=>b('read'));
});
test('Pending notes are invisible until reviewed. Discard, timeout and pause invalidate decisions',t=>{
 const {a,enter,tick,q,approve,save}=fixture(t);enter(a);
 const draft=()=>a('save',{revision:0,...sample});
 const proposal=draft();assert.equal(a('read').summary,'');approve(proposal,'deny');
 const late=draft();tick(300001);assert.throws(()=>approve(late,'save'));save(a);
 q.pause(true);assert.throws(()=>a('read'));q.pause(false);assert.throws(()=>a('read'));
 enter(a);tick(1800001);assert.throws(()=>a('read'));
});
test('Project notes reject unsafe fields, long tokens, paths and terminal controls',t=>{
 const {a,enter}=fixture(t);enter(a);
 for(const summary of ['/home/test','C:\\Project','token = name','test@example.com','Bearer abc','z'.repeat(60),'a\x1bb','\u202Erogue','https://example.org']){
  assert.throws(()=>a('save',{...sample,revision:0,summary}));
 }
 assert.throws(()=>a('save',{...sample,revision:0,ticket:'no'}));
 assert.throws(()=>a('save',{...sample,revision:0,pending:['A','A']}));
});
test('16-entry history cap, scoped deletion and retention on startup',t=>{
 const {admin,a,enter,save,tick}=fixture(t);enter(a);for(let i=0;i<18;i++)save(a,i);
 assert.equal(a('history').revisions.length,16);
 assert.throws(()=>admin.forget(slug,17));admin.forget(slug,18);assert.throws(()=>a('read'));
 enter(a);save(a);tick(31*86400000);assert.deepEqual(admin.localProjects(),[]);
});
import {models,planNext} from './local63.mjs';
const choices=[{name:'Ollama',model:'local:3b'},{name:'LM Studio',model:'model-2'}];
const draft={engine:'blender',steps:[{op:'box',id:'A'}]};
test('Optional fallback restricts discovery and accepts a validated draft only',async()=>{
 assert.deepEqual(await models(async name=>name==='Ollama'?{models:[{name:'local:3b'},{name:'foo:cloud'},{name:'foo',remote_host:'remote'}]}:{data:[{id:'model-2'}]}),choices);
 const requests=[];
 const out=await planNext(sample,choices,()=>true,async(name,url,body)=>{
  requests.push(name);assert.equal(body.stream,false);
  if(name==='Ollama')throw {unavailable:true};
  return {choices:[{message:{content:JSON.stringify(draft)}}]};
 });
 assert.deepEqual(requests,['Ollama','LM Studio']);assert.deepEqual(out.draft,draft);assert.equal(out.objects,1);
});
test('No fallback on ambiguous failure, changed context, wrong editor or malformed plan',async()=>{
 let attempts=0;await assert.rejects(planNext(sample,choices,()=>true,async()=>{attempts++;throw Error();}));assert.equal(attempts,1);
 for(const value of [{...draft,engine:'unity'},{...draft,steps:[{op:'paint',id:'A',rgb:'000000'}]},{}]){
  await assert.rejects(planNext(sample,choices,()=>true,async()=>({message:{content:JSON.stringify(value)}})));
 }
 let active=true;await assert.rejects(planNext(sample,choices,()=>active,async()=>{active=false;return {message:{content:JSON.stringify(draft)}};}));
});
import {privateTemp} from './desktop-privacy.mjs';
import {configure,locations,inspectInstall,repair,uninstall} from './install61.mjs';
test('Repair missing Core files with backup. Uninstall only exact matches, keep notes and unrelated configuration',async t=>{
 const root=await privateTemp(path.join(process.platform==='win32'?process.env.LOCALAPPDATA:os.tmpdir(),'setup63-'));
 t.after(()=>fs.rmSync(root,{recursive:true,force:true,maxRetries:4}));
 const h=path.join(root,'config'),site=locations(root);fs.mkdirSync(h,{mode:0o700});
 const f=path.join(h,'config.toml');fs.writeFileSync(f,'# personal\n',{mode:0o600});
 await configure(site,h);
 fs.unlinkSync(site.target);
 await assert.rejects(uninstall(site,h));
 const x=await repair(site);assert.ok(fs.statSync(x.backup).isDirectory());
 await inspectInstall(site);assert.equal(x.paused,true);
 const extra=path.join(site.core,'unowned.txt');fs.writeFileSync(extra,'local');
 await assert.rejects(uninstall(site,h));assert.equal(fs.readFileSync(extra,'utf8'),'local');
 fs.unlinkSync(extra);
 const result=await uninstall(site,h);
 assert.equal(fs.existsSync(site.root),false);assert.equal(fs.readFileSync(f,'utf8'),'# personal\n');
 assert.equal(fs.existsSync(path.join(result.privateData,'Core')),false);
 assert.ok(fs.statSync(path.join(result.privateData,'Queue','previews.sqlite')).isFile());
});
test('Three new character operations route only to their native editor and reject extra arguments',t=>{
 const {q}=fixture(t);
 for(const [action,engine] of [['rig_copy','blender'],['track_neutral','unreal'],['fit_template','unreal']]){
  const {info}=q.call('origen_metahuman_request',{action});
  assert.equal(info.engine,engine);assert.equal(info.state,'pending');
  assert.throws(()=>q.call('origen_metahuman_request',{action,name:'path'}));
 }
 assert.throws(()=>q.call('origen_metahuman_request',{action:'service_auto_rig'}));
});
import {fetchUpdate,verifyRelease} from './updates63.mjs';
import {generateKeyPairSync,sign,createHash} from 'node:crypto';
test('Signed updater checks the trusted publisher pin, expiry, hash and exact archive name',async()=>{
 const {privateKey,publicKey}=generateKeyPairSync('ed25519');
 const der=publicKey.export({type:'spki',format:'der'});
 const sha=x=>createHash('sha256').update(x).digest('hex');
 const archive=Buffer.from('synthetic archive, no execution');
 const payload=JSON.stringify({product:'Origen MCP',version:65,sha256:sha(archive),bytes:archive.length,expires:Date.now()+600000});
 const packet=JSON.stringify({payload,key:der.toString('base64'),signature:sign(null,Buffer.from(payload),privateKey).toString('base64')});
 const feed='https://example.invalid/updates/release.json';
 const load=async url=>{if(url.href===feed)return Buffer.from(packet);assert.equal(url.href,'https://example.invalid/updates/Origen_MCP_V65.zip');return archive;};
 assert.equal((await fetchUpdate(feed,sha(der),load)).meta.version,65);
 assert.throws(()=>verifyRelease(packet,sha(der),66));assert.throws(()=>verifyRelease(packet,sha(der),64,Date.now()+700000));
 assert.throws(()=>verifyRelease(packet,sha('other')));assert.throws(()=>verifyRelease(packet.replace('Origen','Different'),sha(der)));
 await assert.rejects(fetchUpdate(feed,sha(der),async url=>url.href===feed?Buffer.from(packet):Buffer.alloc(archive.length)));
});
test('Restoring a past checkpoint revokes access, retains history and advances the revision',t=>{
 const {admin,a,enter,save,approve}=fixture(t);
 enter(a);save(a);
 approve(a('save',{...sample,revision:1,summary:'A different draft'}),'save');
 const old=admin.versions(slug)[1];
 assert.throws(()=>admin.restore(slug,{...old,summary:'not reviewed'},2));
 assert.equal(admin.restore(slug,old,2),3);assert.throws(()=>a('read'));
 enter(a);assert.equal(a('read').summary,sample.summary);assert.equal(admin.versions(slug).length,3);
});
test('Operator planning submits only a reviewed draft and collects a released result once',async t=>{
 const {q,admin,a,enter,save}=fixture(t);enter(a);save(a);
 const {projectsMenu}=await import('./local63.mjs');
 const answers=['1','P','1,2','PLAN','QUEUE','S'];
 const visited=[];
 const service=async(name,path)=>{
  if(path==='/api/tags')return {models:[{name:'a'}]};
  if(path==='/v1/models')return {data:[{id:'b'}]};
  visited.push(name);
  if(name==='Ollama')throw {unavailable:true};
  return {choices:[{message:{content:JSON.stringify(draft)}}]};
 };
 await projectsMenu(q,admin,async prompt=>{
  if(prompt.startsWith('S check')){
   const [job]=q.overview();assert.equal(job.state,'pending');
   q.decide({id:job.id,pin:job.pin,op:'approve'});
   const claim=q.claim('blender');
   const result=q.complete(claim,{status:'applied',created:1});
   q.decide({id:job.id,pin:result.resultPin,op:'release'});
  }else assert.equal(q.overview().length,0);
  return answers.shift();
 },service);
 assert.deepEqual(visited,['Ollama','LM Studio']);
 assert.equal(q.overview()[0].state,'collected');
 assert.equal(admin.localProjects()[0].revision,1);
});
