import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs/promises';import os from 'node:os';import path from 'node:path';import {fileURLToPath} from 'node:url';
import {Gateway} from '../src/gateway.mjs';import {bindProject} from '../src/project.mjs';import {validateConfig} from '../src/config.mjs';import {Stdio} from '../src/rpc.mjs';import {args,tool,payload,rpcError} from './passthrough-fixture.mjs';
const fixture=fileURLToPath(new URL('./engine-fixture.mjs',import.meta.url));
const parse=r=>{assert.ok(!r.isError,r.content[0].text);return JSON.parse(r.content[0].text);};
const spec=(id,mode='ok')=>({id,transport:'stdio',enabled:true,command:process.execPath,args:[fixture,mode],tools:{inspect_scene:'read',edit_scene:'approve'},pins:{}});
async function setup(t,{servers=[spec('unity'),spec('blender')],smart=false,guard}={}){
 const dir=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'origen-engine-'));t.after(()=>fs.rm(dir,{recursive:true,force:true}));const root=path.join(dir,'project');for(const d of ['Assets','Packages','ProjectSettings'])await fs.mkdir(path.join(root,d),{recursive:true});await fs.writeFile(path.join(root,'ProjectSettings/ProjectVersion.txt'),'m_EditorVersion: 6000.0.1f1');const file=path.join(dir,'config','config.json');const project=await bindProject(root,'read',file);
 const pin=new Gateway({servers});try{await pin.discover();for(const s of servers)for(const x of pin.status().find(v=>v.id===s.id).tools)if(Object.hasOwn(s.tools,x.upstream))s.pins[x.upstream]=x.fingerprint;}finally{pin.close();}
 const config=validateConfig({servers,project,mode:smart?'smart':'direct'});const g=new Gateway(config,{guard});t.after(()=>g.close());return {g,file,config};
}
const inspect=async(g,server,extra={})=>parse(await g.call('origen_engine_inspect',{server,...extra}));
const step=(r,server,arguments_=args)=>({server,name:r.route,arguments:arguments_});
const preflight=async(g,steps)=>parse(await g.call('origen_engine_preflight',{steps}));
async function batchSetup(t){
 const {g}=await setup(t);
 assert.equal((await g.list()).some(t=>t.name==='origen_engine_batch'),false);
 process.env.ORIGEN_REVIEWED_BATCH='1';
 t.after(()=>{delete process.env.ORIGEN_REVIEWED_BATCH});
 const plan=[];
 for(const server of ['unity','blender']){
  const r=(await inspect(g,server)).tools[0];
  plan.push({...step(r,server),expectedFingerprint:r.fingerprint});
 }
 return {g,plan};
}
test('two pinned engines, native images, approval, ordered progress',async t=>{
 const {g,plan}=await batchSetup(t);
 let approvals=[],progress=[];
 g.approvals.request=async name=>{approvals.push(name);return true};
 const result=await g.call('origen_engine_batch',{steps:plan},undefined,p=>progress.push(p.progress));
 assert.equal(result.isError,false,JSON.stringify(result.content[0]));
 assert.equal(result.content.filter(x=>x.type==='image').length,2);
 assert.equal(result.structuredContent.results.length,2);
 assert.deepEqual(approvals,['engine/batch']);assert.deepEqual(progress,[1,2]);
});
test('batch refuses missing pin and denial, stops on first failure',async t=>{
 const {g,plan}=await batchSetup(t);
 const batch=steps=>g.call('origen_engine_batch',{steps});
 const bad=structuredClone(plan);delete bad[0].expectedFingerprint;
 assert.ok((await batch(bad)).isError);
 g.approvals.request=async()=>false;
 assert.ok((await batch(plan)).isError);
 g.approvals.request=async()=>true;
 plan[0].arguments={...args,code:'tool-error'};
 const r=await batch(plan);
 assert.equal(r.structuredContent.status,'stopped-on-error');assert.equal(r.structuredContent.results.length,1);
});
test('batch preserves separate edit approval and cancellation',async t=>{
 const {g,plan}=await batchSetup(t);
 const edit=(await inspect(g,'unity')).tools[1];
 plan[0]={...step(edit,'unity'),expectedFingerprint:edit.fingerprint};
 const seen=[];
 g.approvals.request=async name=>{seen.push(name);return name==='engine/batch'};
 assert.ok((await g.call('origen_engine_batch',{steps:plan})).isError);
 assert.deepEqual(seen,['engine/batch','unity/edit_scene']);
 const ac=new AbortController();
 g.approvals.request=async()=>true;
 const r=await g.call('origen_engine_batch',{steps:plan},ac.signal,()=>ac.abort());
 assert.equal(r.structuredContent.status,'stopped');
 assert.equal(r.structuredContent.results.length,1);
});
