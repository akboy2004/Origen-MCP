// Explicit, pinned local editor integrations. All tools, including reads, require review.
import {Gateway} from './origen-mcp/src/gateway.mjs';
import {validateConfig} from './origen-mcp/src/config.mjs';
import {targetKey,targetFor,validTarget} from './target62.mjs';
import {checkArguments,checkSchema,hash,canonical} from './origen-mcp/src/policy.mjs';
import {must} from './studio61.mjs';
import {createInterface} from 'node:readline/promises';
function cfg(port,t){
 must(typeof port==='string'&&/^[1-9]\d{3,4}$/.test(port)&&+port>=1024&&+port<=65535);
 return validateConfig({servers:[{id:'studio',enabled:true,transport:'http',url:'http://127.0.0.1:'+port+'/mcp',
 protocolAccess:{metadataKeys:[targetKey]},tools:t?{[t.tool]:'approve'}:{},pins:t?{[t.tool]:t.pin}:{},limits:{discoveryTimeoutMs:8000,callTimeoutMs:45000}}]});
}
const eligible=n=>/^[a-zA-Z][a-zA-Z0-9_.-]{0,79}$/.test(n)&&
 !/(exec|python|command|script|shell|console|system|terminal|eval|credential|password|token|install|delete|destroy|shutdown|upload|download|http|file|code|constructor|prototype)/i.test(n);
function pairedTarget(t,port,standard){
  if(!standard)return targetFor(t);
  if(t.original?._meta?.[targetKey]!==undefined||t.original?.annotations?.readOnlyHint!==true)return null;
  return {project:'ReadOnly',instance:'LocalPort'+port};
}
export async function inventory(port,standard=false){
 const g=new Gateway(cfg(port));
 try{
  await g.discover();const [s]=g.status();must(s.status==='connected');
  return s.tools.filter(t=>eligible(t.upstream)&&pairedTarget(t,port,standard)&&t.schemaSupported&&t.inputSchema.type==='object'&&Buffer.byteLength(JSON.stringify(t.inputSchema))<12000)
   .map(t=>({tool:t.upstream,pin:t.fingerprint,spec:t.inputSchema,target:pairedTarget(t,port,standard)}));
 }finally{g.close();}
}
export async function manage(q){
 must(process.stdin.isTTY);
 const ui=createInterface({input:process.stdin,output:process.stdout});
 try{
  for(const r of q.routes())console.log(r.port,r.tool,r.pin);
  console.log('Pair trusted local /mcp editor tools only. Tool names cannot guarantee behavior. Review arguments, data and project before approval.');
  const input=(await ui.question('Known port, R then port for standard read-only MCP (R3456), or -PORT to forget. Enter cancels > ')).trim();
  const standard=input.startsWith('R'),port=standard?input.slice(1):input;
  if(standard)console.log('No project binding. Choose only a trusted read-only server. Read-only hints are server claims, not guarantees.');
  if(!port)return;
  if(/^-\d{4,5}$/.test(port)){q.unpair(port.slice(1));console.log('Port removed. Inspect any in-flight work.');return;}
  const all=await inventory(port,standard);
  if(!all.length&&standard)throw Error('No compatible read-only tools. Check /mcp, annotations and input schemas.');
  if(!all.length)throw Error('No supported tools advertising _meta["origen/target"]. See STUDIO_GUIDE.md for target binding or use status pairing.');
  all.forEach((x,i)=>console.log(i+1,x.tool,x.pin));
  const chosen=all;
  for(const item of chosen)console.log(JSON.stringify(item,null,2).replace(/[\p{Cf}\u007f-\u009f]/gu,'?'));
  if(await ui.question('Expose all compatible tools and schemas to connected clients and allow requests subject to individual review? Type PAIR > ')!=='PAIR')return;
  const fresh=await inventory(port,standard);
  must(chosen.every(t=>fresh.some(x=>x.tool===t.tool&&x.pin===t.pin)));
  q.pair(port,chosen);console.log('Paired. Call origen_editor_catalog.');
 }finally{ui.close();}
}
export async function dispatch(q,id){
 const job=q.claim('paired',id),p=job.plan;
 let g;
 try{
  const current=()=>q.live(job)&&q.routes().some(r=>r.port===p.port&&r.id===p.route&&r.tool===p.tool&&r.pin===p.pin&&canonical(r.target)===canonical(p.target));
  must(eligible(p.tool)&&validTarget(p.target)&&current());
  g=new Gateway(cfg(p.port,p),{guard:current});await g.discover();
  const t=g.status()[0].tools.find(t=>t.upstream===p.tool);
  const standard=p.target.project==='ReadOnly'&&p.target.instance==='LocalPort'+p.port;
  must(t&&t.exposed&&t.fingerprint===p.pin&&t.mode==='approve'&&canonical(pairedTarget(t,p.port,standard))===canonical(p.target));
  const meta=standard?undefined:{[targetKey]:p.target};
  const review=standard?p.arguments:{arguments:p.arguments,_meta:meta};
  // Bind the single local decision to the exact arguments and pinned schema reviewed in Studio.
  let used=false;
  const original=g.approvals.request.bind(g.approvals);
  g.approvals.request=(tool,args,digest,signal)=>{
   must(!used&&current()&&tool==='studio/'+p.tool&&canonical(args)===canonical(review)&&digest===hash({tool:p.pin,args:p.arguments,...(standard?{}:{_meta:meta})}));
   used=true;
   const waiting=original(tool,args,digest,signal);
   const [entry]=g.approvals.list();must(entry&&entry.digest===digest&&current());
   g.approvals.decide(entry.id,true);return waiting;
  };
  const result=await g.call(t.name,p.arguments,AbortSignal.timeout(70000),undefined,meta);
  must(used&&current());
  // Transport failures are also represented as isError by Gateway. Be conservative.
  if(result.isError||result.resultType&&result.resultType!=='complete')throw Error();
  return q.complete(job,reviewResult(result,t.original.outputSchema));
 }catch{
  if(q.live(job))return q.complete(job,{status:'uncertain',instruction:'Check pairing and actual editor state before retrying.'});
 }finally{g?.close();}
}


// An omitted object is never presented as a partial valid object. Reject unsafe JSON.
export function reviewResult(result,schema){
 const parts=result.content??[];
 const text=parts.filter(x=>x?.type==='text'&&typeof x.text==='string');
 const raw=text.map(x=>x.text).join('\n');
 const bytes=Buffer.from(raw);
 let end=Math.min(bytes.length,6000);
 while(end>0&&(bytes[end]&0xc0)===0x80)end--;
 const out={status:'returned',editorText:bytes.subarray(0,end).toString('utf8'),
  textBytes:bytes.length,truncated:end<bytes.length,omittedBlocks:parts.length-text.length};
 if(result.structuredContent!==undefined||schema!==undefined){
  const data=result.structuredContent;
  must(data&&typeof data==='object'&&!Array.isArray(data));
  checkArguments(data);
  if(schema!==undefined)checkSchema(schema,data);
  out.structuredBytes=Buffer.byteLength(canonical(data));
  if(out.structuredBytes<=12000)out.structuredContent=data;
  else {out.truncated=true;out.structuredOmitted=true;}
 }
 if(!text.length&&!out.structuredContent&&!out.structuredOmitted)throw Error();
 if(out.omittedBlocks)out.truncated=true;
 return out;
}
