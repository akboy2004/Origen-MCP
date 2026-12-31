// Disposable Linux acceptance fixture only. No application account or editor project is opened.
import {mkdtemp,rm,writeFile,readFile,copyFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {locations,stageInstall,probe61} from '../Origen_V64/Core/install61.mjs';
import {Studio,normalize,expand} from '../Origen_V64/Core/studio61.mjs';
import {startPanel} from '../Origen_V64/Core/panel61.mjs';
import {Stdio,PROTOCOLS} from '../Origen_V64/Core/origen-mcp/src/rpc.mjs';
import '../docs/scene.js';
const {plan,gltf,request,accents}=OrigenScene;
const here=fileURLToPath(new URL('.',import.meta.url));
assert.equal(process.platform,'linux','Use this harness on Linux.');
const home=await mkdtemp(join(tmpdir(),'origen-accept-'));
const env={HOME:home,PATH:process.env.PATH,LANG:'C.UTF-8'};
let q,panel,client;
try {
  await writeFile(join(home,'origen-test-only'),'');
  const site=locations(home);
  await stageInstall(site);
  const names=await probe61(site.target);
  console.log('Desktop version 64, local ping, health and',names.length,'tools verified.');
  q=new Studio(site.queue);
  panel=await startPanel(q);
  client=new Stdio({command:process.execPath,args:[site.target]},()=>{});
  const hello=await client.request('initialize',{protocolVersion:PROTOCOLS[0],capabilities:{},clientInfo:{name:'transit-fixture',version:'1'}});
  client.notify('notifications/initialized');
  console.log('MCP stdio',hello.protocolVersion);
  const call=(name,args)=>client.request('tools/call',{name:'origen_'+name,arguments:args});
  for(const accent of accents) for(let gates=1;gates<=5;gates++){
    const spec={gates,accent}, req=request(spec);
    const actions=expand(normalize(req)).steps;
    assert.equal(actions.length,plan(spec).length+1);
    assert.equal(new Set(actions.slice(0,-1).map(a=>a.id)).size,actions.length-1);
    for(const p of plan(spec)){
      const [x,y,z]=p.center,[w,h,d]=p.size;
      assert.ok(actions.some(a=>a.op==='box' && a.position_mm.join() === [x,-z,y].join() && a.scale_percent.join()===[w/10,d/10,h/10].join()));
    }
    const ticket=(await call('scene_request',req)).structuredContent.ticket;
    assert.equal((await call('studio_cancel',{ticket})).structuredContent.state,'cancelled');
  }
  console.log('All 15 browser configurations matched V64 geometry and passed request + cancel.');
  const spec={gates:3,accent:'orange'};
  const preset=JSON.parse(await readFile(join(here,'../Origen_V64/Transit-Plan.json')));
  assert.deepEqual(request(spec),preset);
  const req=(await call('scene_request',preset)).structuredContent;
  const collect=()=>call('studio_collect',{ticket:req.ticket});
  assert.equal((await collect()).isError,true);
  assert.throws(()=>q.claim('blender'));
  q.decide({id:req.id,pin:req.pin,op:'approve'});
  const run=async(name,args=[])=>{
    const {stdout}=await promisify(execFile)('blender',['-b','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',join(here,name),'--',...args],{env,cwd:home,timeout:210000});
    const line=stdout.split('\n').find(s=>s.includes('ORIGEN PASS'));
    assert.ok(line);console.log(line);
  };
  const render=process.argv[2]==='--render';
  await run('native.py',render?['--render']:[]);
  if(render) await copyFile(join(home,'transit.png'),join(here,'../docs/assets/transit.png'));
  const ready=q.overview().find(r=>r.id===req.id);
  assert.equal(ready.state,'review');
  assert.equal((await collect()).isError,true);
  q.decide({id:req.id,pin:ready.resultPin,op:'release'});
  const result=(await collect()).structuredContent.result;
  assert.equal(result.created,27);
  assert.equal((await collect()).isError,true);
  console.log('Scripted local approval + release. Result collected once. Early and repeat collection refused.');
  const exportFile=join(home,'Transit.gltf');
  await writeFile(exportFile,JSON.stringify(gltf(spec)));
  await run('blender.py',[exportFile]);
} finally {
  client?.close();
  await panel?.close();q?.close();
  await rm(home,{recursive:true,force:true,maxRetries:5,retryDelay:250});
}
