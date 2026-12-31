// Explicitly reviewed, single-server discovery. No upstream tools/call requests.
import {guardedConfig} from './config-guard.mjs';
import {Gateway} from './gateway.mjs';
import {validateSchema} from './policy.mjs';
import {safeName,VERSION} from './config.mjs';
export async function integrationCheck(file,id,{reviewed=false}={}){
 if(!reviewed||!safeName(id))throw Error('Supply one reviewed server ID and --reviewed');
 const {config,guard}=await guardedConfig(file);
 const server=config.servers.find(s=>s.id===id);
 if(!server?.enabled)throw Error('Selected server must already be enabled after local review');
 // Only this server starts. Policies remain denied; no tool execution is attempted.
 const g=new Gateway({...config,servers:[{...server,tools:{},pins:{}}]},{guard});
 const started=Date.now();
 try{
  await g.discover();
  const status=g.status()[0];
  const issues=status.tools.filter(t=>!t.schemaSupported).map(t=>{
   let reason='Unsupported or unsafe schema';
   try{validateSchema(t.inputSchema);}catch(e){reason=String(e.message).replace(/[\x00-\x1f\x7f]/g,' ').slice(0,160);}
   return {tool:t.upstream.replace(/[\x00-\x1f\x7f]/g,' ').slice(0,128),reason};
  });
  return {version:VERSION,server:id,transport:server.transport,connected:status.status==='connected'&&!g.closed,protocol:g.servers.get(id).conn?.version??null,discovered:status.tools.length,supported:status.tools.length-issues.length,unsupported:issues.length,issues:issues.slice(0,100),issuesTruncated:issues.length>100,elapsedMs:Date.now()-started,upstreamToolCalls:0,hostVerified:false,configurationModified:false};
 }finally{g.close();}
}
