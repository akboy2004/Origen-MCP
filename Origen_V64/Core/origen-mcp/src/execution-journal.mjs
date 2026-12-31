// Local opt-in metadata journal. Not a replay mechanism, transaction log or proof of engine state.
import fs from 'node:fs/promises';
import {constants} from 'node:fs';
import path from 'node:path';
import {randomBytes} from 'node:crypto';
import {checkRoot,checkBackups} from './project.mjs';
const ids=/^[0-9a-f]{32}$/;
const names=/^operation-([0-9a-f]{32})-(start|end)\.json$/;
const states=new Set(['result-returned','tool-error','rpc-error','outcome-unknown','result-withheld','not-dispatched']);
const MAX_RECORDS=1000,MAX_SCAN=10000,MAX_BYTES=4096;
const schema=(properties,required=[])=>({type:'object',properties,required,additionalProperties:false});
export const journalTools=c=>c.executionJournal&&c.project?[
 {name:'origen_operation_list',description:'Read local metadata receipts for upstream MCP calls. Incomplete records may be running or interrupted. No automatic retry; inspect actual engine state before continuing.',inputSchema:schema({limit:{type:'integer',minimum:1,maximum:50},offset:{type:'integer',minimum:0,maximum:1000}}),annotations:{readOnlyHint:true,destructiveHint:false}},
 {name:'origen_operation_read',description:'Read an individual local upstream MCP operation receipt. No stored command arguments, results or code. Not proof of engine state or host delivery.',inputSchema:schema({id:{type:'string',minLength:32,maxLength:32}},['id']),annotations:{readOnlyHint:true,destructiveHint:false}}
]:[];
async function bound(p){await checkRoot(p);await checkBackups(p);}
function file(p,id,phase){if(typeof id!=='string'||!ids.test(id)||!['start','end'].includes(phase))throw Error('Invalid operation receipt ID');return path.join(p.backups,`operation-${id}-${phase}.json`);}
function validStart(r){
 return typeof r.server==='string'&&/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$/.test(r.server)&&
  typeof r.route==='string'&&/^[a-zA-Z0-9_-]{1,64}$/.test(r.route)&&['read','approve'].includes(r.mode)&&
  typeof r.fingerprint==='string'&&/^[0-9a-f]{64}$/.test(r.fingerprint);
}
function decode(data,p,id,phase) {
 const r=JSON.parse(data);
 if(r?.version!==1||r.id!==id||r.rootId!==p.rootId||r.phase!==phase||
    typeof r.time!=='string'||!Number.isFinite(Date.parse(r.time))||new Date(r.time).toISOString()!==r.time)
  throw Error('Receipt binding mismatch');
 const required=phase==='start'?9:6;
 if(Object.keys(r).length!==required||JSON.stringify(r)+'\n'!==data)throw Error('Invalid or ambiguous receipt');
 if(phase==='start'){
  if(!validStart(r))throw Error('Invalid start receipt');
  return {id,time:r.time,server:r.server,route:r.route,mode:r.mode,fingerprint:r.fingerprint};
 }
 if(!states.has(r.state))throw Error('Invalid receipt state');
 return {time:r.time,state:r.state};
}
async function write(p,id,phase,record){await bound(p);const f=file(p,id,phase),data=JSON.stringify(record)+'\n';if(Buffer.byteLength(data)>MAX_BYTES)throw Error('Receipt too large');const h=await fs.open(f,'wx',0o600);try{await h.writeFile(data);await h.sync();}finally{await h.close();}
 if(process.platform!=='win32'){
  const dir=await fs.open(p.backups,constants.O_RDONLY|constants.O_DIRECTORY);
  try{await dir.sync();}finally{await dir.close();}
 }}
async function read(p,id,phase){await bound(p);const f=file(p,id,phase);let st;try{st=await fs.lstat(f);}catch(e){if(e.code==='ENOENT')return null;throw e;}if(!st.isFile()||st.isSymbolicLink()||st.nlink!==1||st.size>MAX_BYTES)throw Error('Invalid operation receipt file');const h=await fs.open(f,constants.O_RDONLY|(constants.O_NOFOLLOW??0)|(constants.O_NONBLOCK??0));try{const s=await h.stat();if(s.dev!==st.dev||s.ino!==st.ino||s.nlink!==1||!s.isFile()||s.size>MAX_BYTES)throw Error('Receipt changed');const b=Buffer.alloc(s.size+1);let offset=0;while(offset<b.length){const r=await h.read(b,offset,b.length-offset,null);if(!r.bytesRead)break;offset+=r.bytesRead;}const end=await h.stat();if(offset!==s.size||end.mtimeMs!==s.mtimeMs||end.ctimeMs!==s.ctimeMs)throw Error('Receipt changed');return decode(new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(b.subarray(0,offset)),p,id,phase);}finally{await h.close();}}
async function inventory(p){
 await bound(p);
 const starts=new Set(),ends=new Set();
 let scanned=0,partial=false;
 const d=await fs.opendir(p.backups);
 try{
  for await(const e of d){
   if(++scanned>MAX_SCAN){partial=true;break;}
   const m=names.exec(e.name);
   if(!m)continue;
   (m[2]==='start'?starts:ends).add(m[1]);
   if(starts.size>MAX_RECORDS||ends.size>MAX_RECORDS){partial=true;break;}
  }
 }finally{await d.close().catch(()=>{});}
 const orphaned=[...ends].filter(id=>!starts.has(id)).length;
 return {found:[...starts],partial:partial||orphaned>0,orphaned};
}
export async function startOperation(p,{server,route,mode,fingerprint}){if(!validStart({server,route,mode,fingerprint}))throw Error('Invalid start receipt');const {found,partial}=await inventory(p);if(partial||found.length>=MAX_RECORDS)throw Error('Journal incomplete or at capacity. Review receipts locally before dispatch');const id=randomBytes(16).toString('hex');await write(p,id,'start',{version:1,id,rootId:p.rootId,phase:'start',time:new Date().toISOString(),server,route,mode,fingerprint});return id;}
export async function finishOperation(p,id,state){
 if(!states.has(state))throw Error('Invalid receipt state');
 const start=await read(p,id,'start');
 if(!start)throw Error('Missing start receipt');
 const time=new Date().toISOString();
 if(time<start.time)throw Error('Completion predates start');
 await write(p,id,'end',{version:1,id,rootId:p.rootId,phase:'end',time,state});
}
export async function readOperation(p,id){
 const start=await read(p,id,'start');
 if(!start)throw Error('Operation receipt not found');
 const end=await read(p,id,'end');
 if(end&&end.time<start.time)throw Error('Completion predates start');
 return {...start,finishedAt:end?.time??null,state:end?.state??'pending-or-interrupted',
  notice:'Local metadata only. Not proof of engine state or client delivery. Never automatically replay.'};
}
export async function listOperations(p,{offset=0,limit=20}={}){if(!Number.isInteger(offset)||offset<0||offset>1000||!Number.isInteger(limit)||limit<1||limit>50)throw Error('Invalid journal pagination');const {found,partial,orphaned}=await inventory(p);const records=[];let unreadable=orphaned;for(const id of found){try{records.push(await readOperation(p,id));}catch{unreadable++;}}records.sort((a,b)=>b.time.localeCompare(a.time)||b.id.localeCompare(a.id));return {records:records.slice(offset,offset+limit),nextOffset:offset+limit<records.length?offset+limit:null,partial:partial||unreadable>0,unreadable,notice:'Metadata only. Pending or interrupted calls require actual engine-state verification.'};}
