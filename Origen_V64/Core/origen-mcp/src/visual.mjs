// Read-only snapshot handoff. No screen scraping, decoding, resizing or capture here.
import {createHash} from 'node:crypto';
import {setTimeout as delay} from 'node:timers/promises';
import {readVisualBytes,listVisualEntries} from './project.mjs';
const signature=Buffer.from([137,80,78,71,13,10,26,10]);
const table=Uint32Array.from({length:256},(_,n)=>{for(let i=0;i<8;i++)n=n&1?0xedb88320^(n>>>1):n>>>1;return n>>>0;});
export function crc32(bytes){let crc=0xffffffff;for(const n of bytes)crc=table[(crc^n)&255]^(crc>>>8);return (crc^0xffffffff)>>>0;}
export function inspectPng(bytes){
 if(bytes.length<45||!bytes.subarray(0,8).equals(signature))throw Error('Invalid PNG signature');
 let pos=8,count=0,width,height,seenData=false,endedData=false;
 while(pos<bytes.length){if(++count>4096||pos+12>bytes.length)throw Error('Invalid or incomplete PNG chunks');const len=bytes.readUInt32BE(pos);if(len>bytes.length-pos-12)throw Error('Incomplete PNG chunk');const name=bytes.toString('ascii',pos+4,pos+8),end=pos+8+len;
 if(!/^[A-Za-z]{4}$/.test(name)||crc32(bytes.subarray(pos+4,end))!==bytes.readUInt32BE(end))throw Error('Invalid PNG chunk checksum or type');
 if(count===1){if(name!=='IHDR'||len!==13)throw Error('Invalid PNG IHDR');width=bytes.readUInt32BE(pos+8);height=bytes.readUInt32BE(pos+12);const depth=bytes[pos+16],color=bytes[pos+17];const allowed={0:[1,2,4,8,16],2:[8,16],3:[1,2,4,8],4:[8,16],6:[8,16]};if(!width||!height||width>4096||height>4096||!allowed[color]?.includes(depth)||bytes[pos+18]!==0||bytes[pos+19]!==0||bytes[pos+20]>1)throw Error('Invalid PNG dimensions or format');}
 else if(name==='IHDR')throw Error('Duplicate PNG IHDR');
 if(name==='IDAT'){if(endedData)throw Error('Non-contiguous PNG image data');seenData=true;}else if(seenData)endedData=true;
 if(name==='IEND'){if(len!==0||!seenData||end+4!==bytes.length)throw Error('Invalid PNG ending or missing image data');return {width,height};}pos=end+4;
 }throw Error('Incomplete PNG: no IEND');
}
const captureId=/^[0-9a-f]{32}$/;
function checkId(id){if(typeof id!=='string'||!captureId.test(id))throw Error('Capture ID must be 32 lowercase hexadecimal characters');}
export async function readVisual(project,args){checkId(args.id);const {bytes,modifiedAtMs}=await readVisualBytes(project,args.id);if(args.notBeforeMs!==undefined&&modifiedAtMs<args.notBeforeMs)throw Error('Capture is older than the requested freshness threshold');const dims=inspectPng(bytes),sha256=createHash('sha256').update(bytes).digest('hex');if(args.expectedSha256!==undefined&&args.expectedSha256!==sha256)throw Error('Capture hash mismatch; inspect current capture again');const metadata={id:args.id,path:`Assets/OrigenVisualFeedback/capture-${args.id}.png`,mimeType:'image/png',bytes:bytes.length,sha256,...dims,modifiedAtMs,source:'project-file',captureProvenanceVerified:false};return {content:[{type:'image',mimeType:'image/png',data:bytes.toString('base64')},{type:'text',text:JSON.stringify(metadata)}],structuredContent:metadata};}
export async function waitVisual(project,args,{signal,guard=async()=>true}={}){checkId(args.id);const timeout=args.timeoutMs??3000;if(!Number.isInteger(timeout)||timeout<100||timeout>10000)throw Error('Invalid capture wait timeout');const deadline=performance.now()+timeout;for(;;){if(signal?.aborted||!await guard())throw Error('Capture wait cancelled or configuration changed');try{return await readVisual(project,args);}catch(e){if(e.code!=='ENOENT')throw e;}const remaining=deadline-performance.now();if(remaining<=0)throw Error('Capture not published before timeout; no image returned');await delay(Math.min(100,remaining),undefined,{signal});}}
export const listVisual=async(project,args)=>listVisualEntries(project,args.limit??20);
const idSchema={type:'string',minLength:32,maxLength:32};const timeSchema={type:'integer',minimum:0,maximum:8640000000000000};const base={id:idSchema,notBeforeMs:timeSchema,expectedSha256:{type:'string',minLength:64,maxLength:64}};
const tool=(name,description,properties,required=[])=>({name,description,inputSchema:{type:'object',properties,required,additionalProperties:false},annotations:{readOnlyHint:true,destructiveHint:false}});
export const visualTools=project=>project?[
 tool('origen_visual_list','List published capture IDs in the locally approved project capture folder. No image content is read.',{limit:{type:'integer',minimum:1,maximum:100}}),
 tool('origen_visual_read','Return an exact published PNG capture by ID; optional freshness and SHA-256 checks. File provenance is not verified.',base,['id']),
 tool('origen_visual_wait','Wait at most 10 seconds for an exact capture ID to be published by the engine. No capture or action is triggered.',{...base,timeoutMs:{type:'integer',minimum:100,maximum:10000}},['id','notBeforeMs'])]:[];
