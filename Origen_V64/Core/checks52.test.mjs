import {test} from 'node:test';
import assert from 'node:assert/strict';
import {promisify} from 'node:util';
import {execFile} from 'node:child_process';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {mkdtemp,writeFile,readFile,mkdir,rm} from 'node:fs/promises';
import {bindProject,restoreProject} from './origen-mcp/src/project.mjs';
import {review,apply} from './project_review.mjs';
const run=promisify(execFile);
async function temp(t){
  const p=await mkdtemp(join(tmpdir(),'origen-check-'));
  t.after(()=>rm(p,{recursive:true,force:true}));
  return p;
}
async function fixture(t){
  const d=await temp(t),root=join(d,'project'),file=join(d,'config.json'),plan=join(d,'plan.json');
  await mkdir(join(root,'Assets'),{recursive:true});
  await mkdir(join(root,'ProjectSettings'));
  await writeFile(join(root,'ProjectSettings','ProjectVersion.txt'),'marker');
  const project=await bindProject(root,'write',file);
  await writeFile(file,JSON.stringify({servers:[],project}));
  const items=[];
  for(const name of ['a','b']){
    const path='Assets/'+name+'.txt',content=name+'\r\nvalue';
    await writeFile(join(root,path),content);
    items.push({path,expectedSha256:createHash('sha256').update(content).digest('hex'),edits:[{before:'value',after:'done'}]});
  }
  await writeFile(plan,JSON.stringify(items));
  return {file,plan,root,items,batch:await review(file,plan)};
}
test('Review is read only, git accepts the diff, edits are reversible',async t=>{
  const {file,plan,root,batch}=await fixture(t);
  const {stdout,stderr}=await run(process.execPath,['project_review.mjs',file,plan]);
  assert.equal(JSON.parse(stderr).digest,batch.digest);
  assert.equal(stdout,batch.diff);
  const patch=join(root,'change.diff');
  await writeFile(patch,stdout);
  await run('git',['apply','--check',patch],{cwd:root});
  await assert.rejects(apply(batch,'wrong',()=>{}));
  const results=await apply(batch,batch.digest,()=>{});
  assert.equal(results.length,2);
  await assert.rejects(review(file,plan));
  for(const item of results) await restoreProject(batch.project,item.backupReceipt,batch.guard);
  assert.equal((await review(file,plan)).digest,batch.digest);
});
test('Outdated second file recovers first, does not overwrite concurrent edit',async t=>{
  const {root,batch}=await fixture(t);
  const logs=[];
  await writeFile(join(root,'Assets/b.txt'),'concurrent');
  await assert.rejects(apply(batch,batch.digest,x=>logs.push(x)));
  assert.equal(logs.at(-1).recovered,'Assets/a.txt');
  assert.equal(await readFile(join(root,'Assets/a.txt'),'utf8'),'a\r\nvalue');
  assert.equal(await readFile(join(root,'Assets/b.txt'),'utf8'),'concurrent');
});
test('Duplicate targets, settings change and deceptive text blocked',async t=>{
  const {file,plan,items,batch}=await fixture(t);
  await writeFile(plan,JSON.stringify([items[0],items[0]]));
  await assert.rejects(review(file,plan));
  items[0].edits[0].after='\u202e';
  await writeFile(plan,JSON.stringify(items));
  await assert.rejects(review(file,plan));
  await writeFile(file,'{}');
  await assert.rejects(apply(batch,batch.digest,()=>{}));
});
test('Private new profile, five snippets, no overwrite',async t=>{
  const dest=join(await temp(t),'new-profile');
  const {stdout}=await run(process.execPath,['setup_v52.mjs',dest]);
  const info=JSON.parse(stdout);
  assert.equal(info.clients.length,5);
  assert.equal(info.probes,8);
  assert.deepEqual(JSON.parse(await readFile(join(dest,'gateway.json'),'utf8')).servers,[]);
  for (const item of info.clients) {
    assert.equal(createHash('sha256').update(await readFile(item.file)).digest('hex'),item.sha256);
  }
  await assert.rejects(run(process.execPath,['setup_v52.mjs',dest]));
  assert.equal(JSON.parse(await readFile(join(dest,'receipt.json'),'utf8')).profileId,info.profileId);
});
