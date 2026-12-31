import {modernDispatch} from './modern-server.mjs';
import {HostCallbacks} from './host-callbacks.mjs';
import {lines,PROTOCOLS,rpc,MAX_BYTES,UpstreamRpcError} from './rpc.mjs';
import {progressRelay} from './progress.mjs';
import {VERSION,plain} from './config.mjs';
export function validId(id){return typeof id==='string'&&id.length<=256||Number.isSafeInteger(id);}
export class Requests {
 constructor(){this.active=new Map();}
 begin(id){if(this.active.has(id)||this.active.size>=32)return null;const c=new AbortController();this.active.set(id,c);return c;}
 end(id){this.active.delete(id);}
 cancel(id){const c=this.active.get(id);if(c)c.abort();return !!c;}
 close(){for(const c of this.active.values())c.abort();}
}
export function serve(gateway,input=process.stdin,output=process.stdout,{modern=false}={}){
 let initialized=false,ready=false,closed=false;const requests=new Requests();
 const send=m=>{if(closed)return;const data=JSON.stringify(m)+'\n';if(Buffer.byteLength(data)>MAX_BYTES||output.writableLength+Buffer.byteLength(data)>MAX_BYTES*2){stop();input.destroy();return;}output.write(data);};const err=(id,code,message)=>send({jsonrpc:'2.0',id,error:{code,message}});
 const stop=()=>{if(closed)return;closed=true;requests.close();gateway.hostCallbacks.close();gateway.close();};
 gateway.hostCallbacks=new HostCallbacks(send);
 gateway.changed=()=>{if(ready)send(rpc(undefined,'notifications/tools/list_changed'));};gateway.protocolNotification=m=>{if(ready)send(m);};
 lines(input,async m=>{
  if(closed)return;if(plain(m)&&m.method===undefined&&gateway.hostCallbacks.receive(m))return;if(!plain(m)||m.jsonrpc!=='2.0'||typeof m.method!=='string'||!m.method||Object.hasOwn(m,'result')||Object.hasOwn(m,'error')||(m.params!==undefined&&!plain(m.params)))return err(validId(m?.id)?m.id:null,-32600,'Invalid request');
  const id=m.id;if(id!==undefined&&!validId(id))return err(null,-32600,'Invalid id');
  if(id===undefined){if(m.method==='notifications/initialized'&&initialized)ready=true;if(m.method==='notifications/cancelled'&&ready&&validId(m.params?.requestId))requests.cancel(m.params.requestId);return;}
  const c=requests.begin(id);if(!c){if(requests.active.has(id)){stop();input.destroy();return;}return err(id,-32000,'Gateway busy');}
  try{let result;if(modern){result=await modernDispatch(gateway,m,c.signal,progressRelay(m.params?._meta?.progressToken,p=>{if(!c.signal.aborted)send(rpc(undefined,'notifications/progress',p));},{includeMessage:true}));}else switch(m.method){
   case 'initialize':if(initialized)return err(id,-32600,'Already initialized');if(typeof m.params?.protocolVersion!=='string'||!m.params.protocolVersion)return err(id,-32602,'Protocol version required');initialized=true;gateway.hostCallbacks.capabilities=plain(m.params?.capabilities)?m.params.capabilities:{};result={protocolVersion:PROTOCOLS.includes(m.params?.protocolVersion)?m.params.protocolVersion:PROTOCOLS[0],capabilities:{...gateway.capabilities({notifications:true,subscriptions:true}),tools:{listChanged:true}},serverInfo:{name:'origen-mcp',version:VERSION}};break;
   case 'ping':result={};break;
   case 'tools/list':if(!ready)return err(id,-32000,'Not initialized');result={tools:await gateway.list()};break;
   case 'tools/call':if(!ready)return err(id,-32000,'Not initialized');if(typeof m.params?.name!=='string')return err(id,-32602,'Tool name required');result=await gateway.call(m.params.name,m.params.arguments??{},c.signal,progressRelay(m.params._meta?.progressToken,p=>{if(!c.signal.aborted)send(rpc(undefined,'notifications/progress',p));},{includeMessage:true}),m.params._meta);break;
   case 'resources/subscribe':case 'resources/unsubscribe':if(!ready)return err(id,-32000,'Not initialized');result=await gateway.subscription(m.method,m.params??{},c.signal);break;
   case 'resources/list':case 'resources/templates/list':case 'resources/read':case 'prompts/list':case 'prompts/get':case 'completion/complete':if(!ready)return err(id,-32000,'Not initialized');result=await gateway.protocol(m.method,m.params??{},c.signal);break;
   default:return err(id,-32601,'Method not supported');
  }if(!c.signal.aborted){const envelope={jsonrpc:'2.0',id,result};if(Buffer.byteLength(JSON.stringify(envelope))>MAX_BYTES-128)return err(id,-32603,'Gateway response too large; entire response withheld');send(envelope);}
  }catch(e){if(!c.signal.aborted){if(e instanceof UpstreamRpcError)send({jsonrpc:'2.0',id,error:e.payload});else err(id,-32603,'Gateway request failed');}}finally{requests.end(id);}
 },()=>{stop();input.destroy();});input.on('end',stop);input.on('error',stop);output.on('error',stop);return stop;
}
