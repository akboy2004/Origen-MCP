// Studio-only operations. The MCP client can propose a repository URL and see
// the normal ticket lifecycle. It has no access to inspection or installation.
import path from 'node:path';
import fs from 'node:fs/promises';
import {randomBytes} from 'node:crypto';
import {inspectRepository,stageRepository,ConnectError} from './github64.mjs';
import {discoverHub,registerHub,treeDigest} from './hub64.mjs';
function requireThat(value){if(!value)throw Error('Refresh the GitHub request.');}
export function githubReviews(q){
 const reviews=new Map(),closing=new AbortController();
 const vacant=alias=>!q.db.prepare('SELECT 1 FROM sources64 WHERE alias=?').get(alias);
 function current(id,pin){
  const row=q.find(id);
  requireThat(row.engine==='github'&&row.state==='pending'&&row.pin===pin&&row.expires>q.now()&&!q.control());
  return JSON.parse(row.plan);
 }
 function prune(){
  for(const [id,r] of reviews){
   try{current(id,r.pin);requireThat(r.until>q.now());}catch{reviews.delete(id);}
  }
 }
 return {
  state(){
   prune();
   return Object.fromEntries([...reviews].map(([id,r])=>[id,r.view]));
  },
  close(){closing.abort();reviews.clear();},
  // A local operator has already reviewed this exact in-memory snapshot.
  // Use the same queue, staging, pinning and cleanup as a client proposal.
  async connectLocal(resolved){
   const {repository,alias}=resolved.info;
   requireThat(vacant(alias)&&!closing.signal.aborted);
   const {id,pin,ticket}=q.call('origen_github_connect',{repository}).info;
   const approval=randomBytes(24).toString('hex');
   reviews.set(id,{resolved,pin,until:q.now()+300000,view:{approval,info:resolved.info}});
   try{
    await this.approve({id,pin,approval});
    const row=q.overview().find(job=>job.id===id);
    requireThat(row.state==='review');
    q.decide({id,op:'release',pin:row.resultPin});
    const {result}=q.call('origen_studio_collect',{ticket}).info;
    if(result.status!=='connected')throw new ConnectError(result.message||'Check the repository and server requirements.');
    return {server:result.server,compatible:result.compatible,skipped:result.skipped};
   }finally{
    reviews.delete(id);
    if(q.find(id).state==='pending')q.decide({id,pin,op:'deny'});
   }
  },
  async inspect({id,pin}){
   prune();
   const plan=current(id,pin);
   requireThat(!reviews.get(id)?.view.busy&&![...reviews.values()].some(r=>r.view.busy));
   const r={view:{busy:true},pin,until:q.now()+600000};
   reviews.set(id,r);
   try{
    if(!vacant(plan.alias))throw new ConnectError('A server with this alias is already connected. Discard and search its tools.');
    const signal=AbortSignal.any([closing.signal,AbortSignal.timeout(24000)]);
    const resolved=await inspectRepository(plan.repository,signal);
    current(id,pin);
    requireThat(resolved.info.alias===plan.alias&&resolved.info.repository===plan.repository&&reviews.get(id)===r);
    r.resolved=resolved;
    r.view={info:resolved.info,approval:randomBytes(24).toString('hex')};
   }catch(e){
    r.view={error:e instanceof ConnectError?e.message:'Could not read public MCP metadata. Check the URL, network or package format. No server was added.'};
   }
  },
  approve({id,pin,approval}){
   prune();
   const plan=current(id,pin),r=reviews.get(id);
   requireThat(r?.resolved&&r.pin===pin&&approval&&approval===r.view.approval&&vacant(plan.alias));
   q.decide({id,pin,op:'approve'},r.resolved.info);
   reviews.delete(id);
   const job=q.claim('github',id);
   const cancelled=new AbortController();
   const valid=()=>!closing.signal.aborted&&q.live(job)&&vacant(plan.alias);
   const pulse=setInterval(()=>{try{if(!valid())cancelled.abort();}catch{cancelled.abort();}},400);
   const signal=AbortSignal.any([closing.signal,cancelled.signal,AbortSignal.timeout(210000)]);
   return (async()=>{
    let source,installed=false;
    try{
     requireThat(valid());
     source=await stageRepository(path.dirname(q.folder),r.resolved,signal);
     requireThat(valid()&&!signal.aborted);
     const tree=await treeDigest(source.cwd);
     requireThat(valid()&&!signal.aborted);
     const scan=await discoverHub(source);
     requireThat(scan.tools.length&&valid()&&!signal.aborted&&tree===await treeDigest(source.cwd));
     scan.pins.push({tree});
     const result={status:'connected',server:plan.alias,repository:plan.repository,version:r.resolved.info.version||r.resolved.info.commit,
      compatible:scan.tools.length,skipped:scan.skipped,next:'Call origen_find_tools with this server alias for the original task. Request one action for separate review.'};
     registerHub(q,scan,()=>{
      requireThat(!signal.aborted&&q.live(job));
      q.move(q.find(job.id),'review',null,JSON.stringify(result));
     });
     installed=true;
    }catch(e){
     if(!closing.signal.aborted&&q.live(job)){
      q.complete(job,{status:'not_connected',message:e instanceof ConnectError?e.message:'Could not confirm a compatible stdio server. Check the package, its required setup and Studio before retrying. No server was registered.'});
     }
    }finally{
     clearInterval(pulse);
     if(source&&!installed)await fs.rm(source.cwd,{recursive:true,force:true}).catch(()=>{});
    }
   })();
  }
 };
}
