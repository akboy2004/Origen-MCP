// Values can only replace existing scalar placeholders. No eval, prompts, paths or code interpolation.
import {plain} from './config.mjs';
import {checkArguments,hash} from './policy.mjs';
const part={type:'string',minLength:1,maxLength:64};
const path={type:'array',items:part,minItems:1,maxItems:6};
export const bindings={type:'array',minItems:1,maxItems:8,items:{
 type:'object',additionalProperties:false,required:['fromStep','source','target'],
 properties:{fromStep:{type:'integer',minimum:1,maximum:7},source:path,target:path}
}};
function lookup(root,path) {
 let value=root;
 for(const key of path){
  if(!/^[a-zA-Z0-9_-]{1,64}$/.test(key)||['constructor','prototype','__proto__'].includes(key)||
      !(plain(value)||Array.isArray(value))||!Object.hasOwn(value,key)||
      (Array.isArray(value)&&!/^(0|[1-9][0-9]*)$/.test(key)))throw Error('Unknown or unsafe binding path');
  value=value[key];
 }
 return value;
}
function scalar(v){
 if(typeof v==='string')return Buffer.byteLength(v)<=512&&!/[\p{Cc}\p{Cf}\p{Cs}\u2028\u2029]/u.test(v);
 return typeof v==='boolean'||(typeof v==='number'&&Number.isFinite(v)&&(!Number.isInteger(v)||Number.isSafeInteger(v)));
}
export function checkBindings(s,index) {
 const seen=new Set();
 for(const b of s.bindings??[]){
  if(b.fromStep>index)throw Error('Bindings require earlier results');
  const key=JSON.stringify(b.target);
  if(seen.has(key)||!scalar(lookup(s.arguments,b.target)))throw Error('Unique scalar target required');
  seen.add(key);
  for(const k of b.source)if(!/^[a-zA-Z0-9_-]{1,64}$/.test(k)||['constructor','prototype','__proto__'].includes(k))throw Error('Unsafe binding source');
 }
}
export function resolveStep(step,results) {
 checkBindings(step,results.length);
 const args=structuredClone(step.arguments);
 for(const b of step.bindings){
  const previous=results[b.fromStep-1];
  if(!previous||previous.isError||!plain(previous.structuredContent))throw Error('Structured success required');
  const value=lookup(previous.structuredContent,b.source);
  if(!scalar(value)||typeof value!==typeof lookup(args,b.target))throw Error('Incompatible scalar');
  lookup(args,b.target.slice(0,-1))[b.target.at(-1)]=value;
 }
 checkArguments(args);
 return {server:step.server,name:step.name,arguments:args,expectedFingerprint:step.expectedFingerprint};
}
export async function reviewResolved(g,step,results,signal,preflight) {
 const resolved=resolveStep(step,results);
 const plan=await preflight(g,{steps:[resolved]},signal);
 if(!plan.ready||signal?.aborted)throw Error('Resolved preflight failed');
 const review={step:results.length+1,bindings:structuredClone(step.bindings),...structuredClone(resolved)};
 if(!await g.approvals.request('engine/resolved-step',review,hash(review),signal))throw Error('Resolved arguments denied');
 if(signal?.aborted||!await g.checkConfig())throw Error('Consent invalidated');
 return resolved.arguments;
}
