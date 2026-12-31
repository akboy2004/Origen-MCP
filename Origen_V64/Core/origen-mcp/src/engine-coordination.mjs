import {bindings,checkBindings,reviewResolved} from './bindings.mjs';
import {hash} from './policy.mjs';
import {checkSchema} from './policy.mjs';
import {MAX_BYTES} from './rpc.mjs';
const server={type:'string',minLength:1,maxLength:48};
const name={type:'string',minLength:1,maxLength:64};
const obj=properties=>({type:'object',properties,additionalProperties:false});
const step={...obj({server,name,bindings,arguments:{type:'object'},expectedFingerprint:{type:'string',minLength:64,maxLength:64}}),required:['server','name','arguments']};
export const engineTools=project=>project?[
 ...(process.env.ORIGEN_REVIEWED_BATCH==='1'?[{name:'origen_engine_batch',
 description:'Run a locally approved ordered batch. Exact pins required. Optional bindings copy small typed structuredContent scalars from earlier steps into existing placeholders after additional local review. Stops at the first failure. Never retry an uncertain step automatically.',
 inputSchema:{...obj({steps:{type:'array',items:step,minItems:1,maxItems:8}}),required:['steps']},
 annotations:{readOnlyHint:false,destructiveHint:true,idempotentHint:false}}]:[]),
 {name:'origen_engine_inspect',description:'Inspect one locally enabled MCP server. Returns exact original definitions for approved tools, gateway routes, and any bounded upstream discovery RPC error. Does not execute engine tools.',inputSchema:{...obj({server,offset:{type:'integer',minimum:0,maximum:1500},limit:{type:'integer',minimum:1,maximum:20}}),required:['server']},annotations:{readOnlyHint:true,destructiveHint:false}},
 {name:'origen_engine_preflight',description:'Validate a proposed sequence of direct MCP calls across configured servers without executing them. Returns readiness and approval requirements. Call each tool separately afterwards for original results; revalidation still applies.',inputSchema:{...obj({steps:{type:'array',items:step,minItems:1,maxItems:8}}),required:['steps']},annotations:{readOnlyHint:true,destructiveHint:false}}
]:[];
export async function inspectEngine(g,args,signal){
 const x=g.servers.get(args.server);if(!x?.s.enabled)throw Error('Selected server is not enabled');
 if(signal?.aborted)throw Error('Request cancelled');
 // Avoid overlapping discovery with an active engine operation.
 if(!x.busy)await g.refresh(x);
 if(signal?.aborted||!await g.checkConfig())throw Error('Request cancelled or configuration changed');
 const approved=[...x.tools.values()].filter(t=>t.exposed);const offset=args.offset??0,limit=args.limit??10;
 const result={server:x.s.id,status:x.status,busy:x.busy,protocol:x.conn?.version??null,discovered:x.tools.size,approved:approved.length,offset,tools:[],nextOffset:null,upstreamToolCalls:0, ...(x.discoveryFailure?{discoveryFailure:x.discoveryFailure}:{})};
 for(const t of approved.slice(offset,offset+limit)){
  const entry={route:t.name,mode:t.mode,fingerprint:t.digest,original:t.original};
  if(Buffer.byteLength(JSON.stringify({content:[{type:'text',text:JSON.stringify({...result,tools:[...result.tools,entry]})}]}))>MAX_BYTES-8192){if(!result.tools.length)throw Error('One tool definition exceeds inspection budget; use direct tools/list');break;}
  result.tools.push(entry);
 }
 if(offset+result.tools.length<approved.length)result.nextOffset=offset+result.tools.length;
 return result;
}
export async function preflightEngines(g,{steps},signal){
 const snapshots=new Map();
 // Only selected enabled engines are refreshed. No tools/call, no approval requests.
 for(const id of new Set(steps.map(s=>s.server))){
  if(signal?.aborted||!await g.checkConfig())throw Error('Request cancelled or configuration changed');
  const x=g.servers.get(id);if(!x?.s.enabled)continue;
  if(!x.busy)await g.refresh(x);snapshots.set(id,x);
 }
 if(signal?.aborted||!await g.checkConfig())throw Error('Request cancelled or configuration changed');
 const results=[];for(const [index,s] of steps.entries())results.push(await (async()=>{
  const x=snapshots.get(s.server);const t=x?.tools.get(s.name);const base={step:index+1,server:s.server,name:s.name};
  const block=reason=>({...base,status:'blocked',reason});
  if(!x)return block('Selected server is not enabled');
  if(x.busy)return block('Selected server is busy');
  if(x.status!=='connected'||x.conn?.closed)return block('Selected server is unavailable');
  if(!t?.exposed)return block('Exact route is unknown or not approved on selected server');
  if(s.expectedFingerprint&&s.expectedFingerprint!==t.digest)return block('Tool fingerprint changed');
  if(Buffer.byteLength(JSON.stringify(s.arguments))>(x.s.limits?.maxArgumentBytes??262144))return block('Server argument size limit');
  try{checkBindings(s,index);await g.validateToolArguments(t,s.arguments,signal); }catch(e){return block(e.message);}
  return {...base,...(s.bindings?{resolvedReviewRequired:true,placeholderOnly:true}:{}),upstreamName:t.upstream,fingerprint:t.digest,status:t.mode==='approve'?'local-approval-required':'ready'};
 })());
 return {ready:results.every(r=>r.status!=='blocked'),steps:results,upstreamToolCalls:0,approvalGranted:false,notice:'Planning only. Execute direct tools individually; permissions, schema and connection are revalidated at dispatch. No automatic replay.'};
}

// User approval covers this exact sequence. Each underlying tool also enforces its own policy.
export async function runBatch(g, args, signal, progress) {
 if (g.runningBatch) throw Error('Another batch is active');
 args=structuredClone(args);
 g.runningBatch = true;
 try {
  const plan = await preflightEngines(g,args,signal);
  if (!plan.ready || plan.steps.some((s,i)=>s.fingerprint!==args.steps[i].expectedFingerprint))
   throw Error('Preflight failed or exact fingerprint missing');
  if (!await g.approvals.request('engine/batch',structuredClone(args),hash(args),signal))
   throw Error('Batch was not approved');
  const results=[], blocks=[];
  const output=(status,step)=>({
   isError:status!=='complete',
   content:[{type:'text',text:JSON.stringify({status,step,completed:results.filter(x=>!x.isError).length,replay:false})},...blocks],
   structuredContent:{status,step,results}
  });
  for (const [index,s] of args.steps.entries()) {
   const n=index+1;
   if (signal?.aborted || !await g.checkConfig()) return output('stopped',n);
   let result,actual=s.arguments;
   if(s.bindings){
    try{actual=await reviewResolved(g,s,results,signal,preflightEngines);}
    catch{return output('binding-blocked',n);}
   }
   try {
    result=await g.call(s.name,actual,signal,undefined,undefined,
     {batchPin:{server:s.server,digest:s.expectedFingerprint}});
   } catch {return output('outcome-unknown',n);}
   if (signal?.aborted || !await g.checkConfig()) return output('outcome-unknown',n);
   results.push(result);
   const content=result.content??[];
   for(const block of content)blocks.push(block);
   if (Buffer.byteLength(JSON.stringify(output('complete',n)))>MAX_BYTES-16384) {
    results.pop();
    blocks.length-=content.length;
    return output('last-result-withheld-check-upstream',n);
   }
   if (result.isError) return output('stopped-on-error',n);
   progress?.({progress:n,total:args.steps.length,message:'Completed step '+n});
  }
  return output('complete',results.length);
 } finally {g.runningBatch=false;}
}
