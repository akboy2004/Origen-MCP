// F3 and undo/redo in one factory-default Blender process and a private Studio.
// Requires a usable display and a trusted local Blender binary.
import {Studio} from '../studio61.mjs';
import {startPanel} from '../panel61.mjs';
import {mkdtemp, mkdir, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';

const base = await mkdtemp(join(tmpdir(), 'origen-blender-'));
const folder = join(base, 'OrigenMCP-V64', 'Queue');
let q, panel;
try {
  await mkdir(folder, {mode:0o700, recursive:true});
  q = new Studio(folder, {create:true});
  panel = await startPanel(q);
  const job = q.call('origen_scene_request', {
    engine:'blender', steps:[
      {op:'box',id:'KeyboardTest',position_mm:[625,0,0]},
      {op:'inspect',id:'KeyboardTest'}
    ]}).info;
  q.decide({op:'approve', id:job.id, pin:job.pin});
  const env = {HOME:base,LOCALAPPDATA:base,APPDATA:base,USERPROFILE:base,
    ORIGEN_DISPOSABLE_BLENDER_TEST:'1',BLENDER_USER_RESOURCES:base,
    PYTHONDONTWRITEBYTECODE:'1', TMPDIR:base, TEMP:base, TMP:base};
  for (const key of ['PATH','DISPLAY','XAUTHORITY','LANG','SystemRoot',
      'LIBGL_ALWAYS_SOFTWARE','LP_NUM_THREADS','OMP_NUM_THREADS']) {
    if (process.env[key]) env[key]=process.env[key];
  }
  const py = fileURLToPath(new URL('./blender_ui62.py',import.meta.url));
  const child = spawn(process.argv[2] || 'blender', [
    '--factory-startup','--disable-autoexec','--enable-event-simulate',
    '-t','1','--python-exit-code','1','--python',py
  ], {env, cwd:base, stdio:['ignore','pipe','inherit'],timeout:90000});
  let log='';
  child.stdout.on('data', b => {log=(log+b).slice(-8192);});
  const code = await new Promise((resolve,reject) => {
    child.once('error', reject);
    child.once('close', resolve);
  });
  console.log(log);
  assert.equal(code,0);
  assert.match(log,/BL62 UI OK/);
  const [entry]=q.overview();
  assert.equal(entry.state,'review');
  assert.equal(entry.result.x_mm,625);
  q.decide({op:'release',id:job.id,pin:entry.resultPin});
  const collect=()=>q.call('origen_studio_collect',{ticket:job.ticket}).info.result;
  assert.equal(collect().created,1);
  assert.throws(collect);
  console.log('BL62 one native result collected');
} finally {
  await panel?.close();
  q?.close();
  await rm(base,{recursive:true,force:true});
}
