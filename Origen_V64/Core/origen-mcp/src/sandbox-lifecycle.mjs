// Owner-only, fail-closed Windows Sandbox CLI orchestration. No MCP tool dispatch.
import {execFile} from 'node:child_process';
import path from 'node:path';
import {executableDigest} from './execution.mjs';
const guid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export function parseSandboxList(raw){
 let parsed;try{parsed=JSON.parse(raw.replace(/^\uFEFF/,''));}catch{throw Error('Unrecognized wsb list JSON; inspect locally; no sandbox started');}
 const rows=Array.isArray(parsed)?parsed:parsed?.sandboxes??parsed?.Sandboxes;
 if(!Array.isArray(rows)||rows.length>64)throw Error('Unsupported wsb list response; inspect locally');
 const seen=new Set();return rows.map(row=>{const id=row?.id??row?.Id??row?.ID;const status=row?.status??row?.Status;if(typeof id!=='string'||!guid.test(id)||typeof status!=='string'||!['running','stopped'].includes(status.toLowerCase())||seen.has(id.toLowerCase()))throw Error('Ambiguous wsb instance list; inspect locally');seen.add(id.toLowerCase());return {id:id.toLowerCase(),status:status.toLowerCase()};});
}
export async function makeSandboxController(exe,expected){
 if(process.platform!=='win32')throw Error('Managed Sandbox requires Windows; no host fallback');
 if(typeof exe!=='string'||path.basename(exe).toLowerCase()!=='wsb.exe'||typeof expected!=='string'||! /^[0-9a-f]{64}$/.test(expected))throw Error('Supply reviewed absolute wsb.exe and SHA-256');
 const verify=async()=>{if(await executableDigest(exe)!==expected)throw Error('Reviewed wsb.exe changed; no command dispatched');};await verify();
 const run=async(args,timeout=30000)=>{await verify();return new Promise((resolve,reject)=>execFile(exe,args,{shell:false,windowsHide:true,timeout,maxBuffer:65536,encoding:'utf8'},(error,stdout)=>error?reject(Error(`wsb ${args[0]} failed or timed out; outcome may be unknown`)):resolve(stdout)));};
 return {list:async()=>parseSandboxList(await run(['list','--raw'])),start:(id,xml)=>run(['start','--id',id,'--config',xml,'--raw'],120000),connect:id=>run(['connect','--id',id,'--raw'],30000),stop:id=>run(['stop','--id',id,'--raw'],60000)};
}
