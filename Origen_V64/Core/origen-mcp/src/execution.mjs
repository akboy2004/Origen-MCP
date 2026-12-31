import {validateWindowsJob,windowsJobLaunch} from './windows-job.mjs';
import {validateProcessLimits,limitedLaunch} from './process-limits.mjs';
// Fixed and explicitly opted-in, per-call reviewed argument recipes. This is NOT an operating-system sandbox.
import fs from 'node:fs/promises';
import {constants} from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import {projectInfo,withProjectLock} from './project.mjs';
const sha=/^[a-f0-9]{64}$/;
const validName=/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$/;
const MAX_EXEC=256*1024*1024;
const same=(a,b)=>process.platform==='win32'?a.toLowerCase()===b.toLowerCase():a===b;
const regular=o=>o&&typeof o==='object'&&!Array.isArray(o);
const validDigest=x=>typeof x==='string'&&sha.test(x);
const bounds=(x,min,max)=>Number.isInteger(x)&&x>=min&&x<=max;
export function validateExecution(profiles,project){
 if(!Array.isArray(profiles)||profiles.length>16||!project||project.mode!=='write')throw Error('Execution profiles require a writable bound project; maximum 16');
 const ids=new Set();for(const p of profiles){validateWindowsJob(p?.windowsJob);validateProcessLimits(p?.processLimits);if(p?.windowsJob&&p?.processLimits)throw Error('Conflicting OS process limits');if(!regular(p)||Object.keys(p).some(k=>!['id','description','command','args','sha256','timeoutMs','maxOutputBytes','projectId','argumentMode','processLimits','windowsJob'].includes(k))||p.argumentMode!==undefined&&p.argumentMode!=='reviewed-suffix'||p.argumentMode==='reviewed-suffix'&&p.args?.length>=32||typeof p.id!=='string'||!validName.test(p.id)||ids.has(p.id)||typeof p.description!=='string'||!p.description.trim()||p.description.length>200||typeof p.command!=='string'||!path.isAbsolute(p.command)||p.command.includes('\0')||p.command.length>4096||process.platform==='win32'&&!/\.exe$/i.test(p.command)||!Array.isArray(p.args)||p.args.length>32||p.args.some(x=>typeof x!=='string'||x.includes('\0')||x.length>2048)||!validDigest(p.sha256)||!bounds(p.timeoutMs,100,120000)||!bounds(p.maxOutputBytes,1024,65536)||p.projectId!==project.rootId)throw Error('Invalid or duplicate local execution profile');ids.add(p.id);}
 return profiles;
}
export async function executableDigest(command){
 if(typeof command!=='string'||!path.isAbsolute(command)||command.includes('\0'))throw Error('Use an absolute executable path');
 if(process.platform==='win32'&&!/\.exe$/i.test(command))throw Error('Windows execution requires a native .exe');
 const l=await fs.lstat(command);if(!l.isFile()||l.isSymbolicLink()||!same(await fs.realpath(command),command)||l.size>MAX_EXEC||l.size<1)throw Error('Executable must be a canonical bounded regular file');
 if(process.platform!=='win32')await fs.access(command,constants.X_OK);
 const h=await fs.open(command,constants.O_RDONLY|(constants.O_NOFOLLOW??0)|(constants.O_NONBLOCK??0));try{const s=await h.stat();if(!s.isFile()||s.dev!==l.dev||s.ino!==l.ino||s.size!==l.size)throw Error('Executable changed');const hash=createHash('sha256');let bytes=0;for await(const b of h.createReadStream({autoClose:false})){bytes+=b.length;if(bytes>MAX_EXEC)throw Error('Executable exceeded limit');hash.update(b);}const end=await h.stat(),latest=await fs.lstat(command);if(bytes!==s.size||end.size!==s.size||end.mtimeMs!==s.mtimeMs||end.ctimeMs!==s.ctimeMs||latest.dev!==s.dev||latest.ino!==s.ino||latest.mtimeMs!==s.mtimeMs||latest.ctimeMs!==s.ctimeMs||!same(await fs.realpath(command),command))throw Error('Executable changed during verification');return hash.digest('hex');}finally{await h.close();}
}
export async function makeExecutionProfile(raw,project){
 if(!regular(raw)||Object.keys(raw).some(k=>!['id','description','command','args','timeoutMs','maxOutputBytes','argumentMode','processLimits','windowsJob'].includes(k)))throw Error('Invalid local recipe fields');await projectInfo(project);const p={...raw,args:raw.args??[],timeoutMs:raw.timeoutMs??30000,maxOutputBytes:raw.maxOutputBytes??32768,projectId:project.rootId,sha256:'0'.repeat(64)};validateExecution([p],project);p.sha256=await executableDigest(p.command);return p;
}
// Dynamic input is never an executable, cwd, environment or shell selection. It is
// appended to an explicitly enabled local profile and the full invocation is reviewed.
export function resolveExecutionProfile(profile,requestedArgs,project){
 validateExecution([profile],project);
 if(requestedArgs===undefined){if(profile.argumentMode==='reviewed-suffix')throw Error('Dynamic recipe requires explicit arguments');return structuredClone(profile);}
 if(profile.argumentMode!=='reviewed-suffix')throw Error('Recipe does not allow dynamic arguments');
 if(!Array.isArray(requestedArgs)||!requestedArgs.length||requestedArgs.length>16||requestedArgs.some(x=>typeof x!=='string'||x.includes('\0')||x.length>2048||Buffer.from(x).toString('utf8')!==x)||Buffer.byteLength(JSON.stringify(requestedArgs))>8192)throw Error('Invalid or oversized dynamic arguments');
 const {argumentMode,...fixed}=structuredClone(profile);const resolved={...fixed,args:[...fixed.args,...requestedArgs]};validateExecution([resolved],project);
 // Conservative bound even on Windows, allowing for command-line quoting expansion.
 if(resolved.command.length+resolved.args.reduce((n,a)=>n+2*a.length+3,0)>24000)throw Error('Combined command line exceeds safe bound');return resolved;
}
const recipeId={type:'string',minLength:1,maxLength:48};
export const executionTools=(profiles,project)=>project?.mode==='write'&&profiles?.length?[{name:'origen_execution_list',description:'List locally reviewed execution recipes and whether per-call arguments are enabled.',inputSchema:{type:'object',properties:{},additionalProperties:false},annotations:{readOnlyHint:true}},{name:'origen_execution_run',description:'Request one fixed local command recipe. Requires local approval every time. Not an OS sandbox; output is untrusted.',inputSchema:{type:'object',properties:{id:recipeId},required:['id'],additionalProperties:false},annotations:{readOnlyHint:false,destructiveHint:true}},...(profiles.some(p=>p.argumentMode==='reviewed-suffix')?[{name:'origen_execution_run_reviewed',description:'Append exact arguments to a locally opted-in executable recipe. Every complete command requires fresh local approval. Runs with OS user permissions, NOT sandboxed; no automatic retry.',inputSchema:{type:'object',properties:{id:recipeId,args:{type:'array',minItems:1,maxItems:16,items:{type:'string',maxLength:2048}}},required:['id','args'],additionalProperties:false},annotations:{readOnlyHint:false,destructiveHint:true,idempotentHint:false}}]:[])]:[];
export function executionList(profiles){return profiles.map(({id,description,timeoutMs,maxOutputBytes,argumentMode})=>({id,description,timeoutMs,maxOutputBytes,argumentMode:argumentMode??'fixed',approvalRequired:true,osSandbox:false}));}
export async function executionPreview(profile,project){validateExecution([profile],project);if(profile.argumentMode!==undefined)throw Error('Resolve dynamic arguments before reviewing execution');await projectInfo(project);if(await executableDigest(profile.command)!==profile.sha256)throw Error('Executable fingerprint changed; review locally again');return {id:profile.id,description:profile.description,command:profile.command,args:profile.args,cwd:project.root,sha256:profile.sha256,timeoutMs:profile.timeoutMs,maxOutputBytes:profile.maxOutputBytes,...(profile.processLimits?{processLimits:profile.processLimits}:{}),...(profile.windowsJob?{windowsJob:profile.windowsJob}:{}),warning:'Runs with your OS user permissions, NOT sandboxed. Executable, arguments, project code and output may access or expose sensitive data. Approve only trusted recipes.'};}
function decodeOutput(chunks){const b=Buffer.concat(chunks);try{return {value:new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(b),encoding:'utf-8'};}catch{return {value:b.toString('base64'),encoding:'base64'};}}
function restrictedEnv(){const env={};for(const key of Object.keys(process.env)){if(/^(systemroot|windir)$/i.test(key))env[key]=process.env[key];}return env;}
export async function runExecution(profile,project,{guard=async()=>true,signal}={}){
 return withProjectLock(project,async()=>{await executionPreview(profile,project);const launch=await windowsJobLaunch(await limitedLaunch({command:profile.command,args:profile.args},profile.processLimits),profile.windowsJob);if(signal?.aborted||!await guard()||signal?.aborted)throw Error('Execution cancelled or configuration changed before dispatch');
 return new Promise((resolve,reject)=>{let child;const started=Date.now(),output={stdout:[],stderr:[]};let bytes=0,reason=null,settled=false,interval,timer,watchdog,checking=false,exitObserved=false;
 const group=process.platform!=='win32';
 const stop=why=>{if(reason===null)reason=why;if(!child?.pid)return;try{if(group)process.kill(-child.pid,'SIGKILL');else child.kill('SIGKILL');}catch{}if(!watchdog)watchdog=setTimeout(()=>finish(null,null),1500);};
 const cleanup=()=>{clearInterval(interval);clearTimeout(timer);clearTimeout(watchdog);signal?.removeEventListener('abort',abort);};
 function finish(code,sig){if(settled)return;settled=true;cleanup();if(group&&child?.pid){try{process.kill(-child.pid,'SIGKILL');}catch{}}child?.stdout?.destroy();child?.stderr?.destroy();const out=decodeOutput(output.stdout),err=decodeOutput(output.stderr);resolve({id:profile.id,exitCode:code,signal:sig??null,status:exitObserved?(reason??(code===0?'completed':'failed')):'termination-unconfirmed',terminationReason:reason,processExitObserved:exitObserved,elapsedMs:Date.now()-started,stdout:out.value,stderr:err.value,stdoutEncoding:out.encoding,stderrEncoding:err.encoding,outputLimitReached:reason==='output-limit',capturedBytes:bytes,outputUntrusted:true,osSandbox:false,automaticRetry:false});}
 const abort=()=>stop('cancelled');
 try{child=spawn(launch.command,launch.args,{cwd:project.root,env:restrictedEnv(),shell:false,windowsHide:true,detached:group,stdio:['ignore','pipe','pipe']});}catch(e){reject(Error('Local command could not start'));return;}
 child.on('error',()=>{if(settled)return;settled=true;cleanup();reject(Error('Local command could not start'));});
 for(const stream of ['stdout','stderr'])child[stream].on('data',chunk=>{if(settled)return;const remaining=profile.maxOutputBytes-bytes;const taken=chunk.subarray(0,Math.max(0,remaining));if(taken.length){output[stream].push(taken);bytes+=taken.length;}if(chunk.length>remaining)stop('output-limit');});
 child.on('close',(code,sig)=>finish(code,sig));child.on('exit',()=>{exitObserved=true;if(group&&child.pid){try{process.kill(-child.pid,'SIGKILL');}catch{}}});
 timer=setTimeout(()=>stop('timeout'),profile.timeoutMs);
 interval=setInterval(async()=>{if(checking||settled)return;checking=true;try{if(!await guard()&&!settled)stop('configuration-changed');}catch{if(!settled)stop('configuration-changed');}finally{checking=false;}},250);
 signal?.addEventListener('abort',abort,{once:true});if(signal?.aborted)abort();
 });});
}
