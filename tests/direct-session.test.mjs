import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {Studio} from '../Origen_V64/Core/studio61.mjs';
import {ChatAccess} from '../Origen_V64/Core/chat64.mjs';

for (const mode of ['tunnel','https']) {
 test(mode+' permits one action across clients until collected or cancelled', t=>{
  const dir=mkdtempSync(join(tmpdir(),'origen-session-'));
  const q=new Studio(dir,{create:true}), other=new Studio(dir);
  t.after(()=>{other.close();q.close();rmSync(dir,{recursive:true,force:true});});
  const a=new ChatAccess(q),b=new ChatAccess(other);
  a.change({mode});
  const plan={engine:'unity',steps:[{op:'box',id:'Test'}]};
  const request=()=>b.call(mode,'origen_scene_request',plan);
  const foreign=()=>other.call('origen_scene_request',{...plan,engine:'blender'}).info;
  const first=a.call(mode,'origen_scene_request',plan);
  const status=()=>b.call(mode,'origen_studio_status',{ticket:first.ticket}).state;
  assert.equal(status(),'pending');
  assert.throws(request);
  assert.throws(foreign);
  assert.equal(b.call(mode,'origen_find_tools',{}).total,0);
  assert.equal(q.overview().length,1);
  q.decide({...first,op:'approve'});
  assert.throws(request);
  const run=q.claim('unity',first.id);
  assert.throws(request);
  const ready=q.complete(run,{status:'applied',created:1});
  assert.throws(request);
  q.decide({id:first.id,pin:ready.resultPin,op:'release'});
  assert.throws(request);
  assert.equal(b.call(mode,'origen_studio_collect',{ticket:first.ticket}).result.created,1);
  const second=request();
  assert.equal(b.call(mode,'origen_studio_cancel',{ticket:second.ticket}).state,'cancelled');
  const third=foreign();
  assert.throws(request);
  assert.equal(other.call('origen_studio_cancel',{ticket:third.ticket}).info.state,'cancelled');
  assert.equal(request().state,'pending');
 });
}
