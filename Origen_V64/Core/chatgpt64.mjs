// Secure MCP Tunnel stdio target. No Codex configuration, command execution or public listener.
import {serve} from './origen-mcp/src/server.mjs';
import {Studio,must} from './studio61.mjs';
import {ChatAccess} from './chat64.mjs';
import {locations,inspectInstall} from './install61.mjs';
const site=locations();
must(process.argv.length===2);
await inspectInstall(site);
const q=new Studio(site.queue),chat=new ChatAccess(q);
const endpoint={
 capabilities:()=>({tools:{listChanged:true}}),
 list:()=>chat.list('tunnel'),
 call(name,args,signal){
  try{
   must(!signal.aborted);
   const data=chat.call('tunnel',name,args);
   return {content:[{type:'text',text:JSON.stringify(data)}],structuredContent:data};
  }catch{return {isError:true,content:[{type:'text',text:'Check active Studio access, connected tools, plan, status and expiry. Do not retry uncertain requests.'}]};}
 },
 close(){clearInterval(watch);q.close();}
};
let names=JSON.stringify(endpoint.list());
const watch=setInterval(()=>{
 const next=JSON.stringify(endpoint.list());
 if(names!==next){names=next;endpoint.changed?.();}
},3000);
watch.unref();
serve(endpoint);
