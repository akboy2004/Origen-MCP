// Local operator only. No Git command, repository hooks or network access.
import {createHash} from 'node:crypto';
import {isAbsolute} from 'node:path';
import {pathToFileURL} from 'node:url';
import {guardedConfig} from './origen-mcp/src/config-guard.mjs';
import {readRegular} from './origen-mcp/src/admin.mjs';
import {prepareProjectPatch,readProject,writeProject,restoreProject} from './origen-mcp/src/project.mjs';

const hash=value=>createHash('sha256').update(value).digest('hex');
function lines(text,prefix){
  if (!text) return {count:0,text:''};
  const rows=text.split('\n');
  if (text.endsWith('\n')) rows.pop();
  return {count:rows.length,text:rows.map(s=>prefix+s+'\n').join('')+
    (text.endsWith('\n')?'':'\\ No newline at end of file\n')};
}
export async function review(file,planFile){
  if (!isAbsolute(file)||!isAbsolute(planFile)) throw Error('Use absolute files');
  const {config,guard}=await guardedConfig(file);
  const project=config.project;
  const raw=await readRegular(planFile);
  const plan=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
  if (!Array.isArray(plan)||!plan.length||plan.length>8||project?.mode!=='write') throw Error('Review requires a bound test project and 1–8 edits');
  const paths=new Set(),changes=[];
  let diff='';
  for (const item of plan){
    const name=item?.path;
    if (typeof name!=='string'||!/^Assets\/[a-zA-Z0-9_./-]+$/.test(name)||paths.has(name.toLowerCase())) throw Error('Duplicate or unsupported path');
    paths.add(name.toLowerCase());
    const {write,review}=await prepareProjectPatch(project,item);
    const old=await readProject(project,name);
    if (old.sha256!==write.expectedSha256||review.newSha256===old.sha256||hash(old.content)!==old.sha256) throw Error('File changed, unsupported encoding or no change');
    if (/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]|\r(?!\n)/u.test(old.content+'\n'+write.content)) throw Error('Unsafe display characters');
    const a=lines(old.content,'-'),b=lines(write.content,'+');
    diff+='diff --git a/'+name+' b/'+name+'\n--- a/'+name+'\n+++ b/'+name+'\n@@ -'+(a.count?1:0)+','+a.count+' +'+(b.count?1:0)+','+b.count+' @@\n'+a.text+b.text;
    changes.push(write);
  }
  if (!await guard()) throw Error('Settings changed');
  const digest=hash(JSON.stringify(['V52',project,hash(raw),hash(diff)]));
  return {project,guard,changes,diff,digest};
}

export async function apply(batch,confirmation,log){
  const {project,guard,changes,digest}=batch;
  if (confirmation!==digest||!await guard()) throw Error('Review the current diff and settings');
  const written=[];
  try {
    for (const change of changes) {
      const item=await writeProject(project,change,guard);
      written.push(item);
      log({written:item});
    }
    for (const item of written) {
      if (!await guard()||(await readProject(project,item.path)).sha256!==item.sha256) throw Error('Post-check failed');
    }
    return written;
  } catch {
    for (const item of written.reverse()){
      try {
        await restoreProject(project,item.backupReceipt,guard);
        log({recovered:item.path});
      } catch {log({manualReviewRequired:item});}
    }
    throw Error('Stopped. Verify each receipt and any unconfirmed changes locally.');
  }
}
if (process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
  try {
    const [file,plan,action,pin]=process.argv.slice(2);
    if (!(process.argv.length===4||(process.argv.length===6&&action==='--apply-reviewed'))) throw Error('Expected CONFIG PLAN [--apply-reviewed DIGEST]');
    const batch=await review(file,plan);
    if(action) console.log(JSON.stringify({verified:await apply(batch,pin,x=>console.error(JSON.stringify(x)))}));
    else {
      console.error(JSON.stringify({project:batch.project.root,digest:batch.digest,warning:'Review every line offline. Unity may execute edited code when opened.'}));
      process.stdout.write(batch.diff);
    }
  } catch (e) {console.error(JSON.stringify({error:e.message}));process.exitCode=2;}
}
