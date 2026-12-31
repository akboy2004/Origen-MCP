// Legacy MCP 2025-11-25 resource subscriptions. Only approved exact URIs and stdio upstreams.
import {plain} from './config.mjs';
import {MAX_BYTES,UpstreamRpcError} from './rpc.mjs';
import {reviewedMeta} from './protocol-access.mjs';
import {checkArguments} from './policy.mjs';
const err=(message,code=-32602)=>new UpstreamRpcError({code,message});
const approved=(s,k)=>s.enabled&&s.transport==='stdio'?(s.protocolAccess?.[k]??[]):[];
export function notificationCaps(config,caps,{notifications=false,subscriptions=false}={}){
 if(notifications){for(const k of ['resources','prompts'])if(caps[k]&&config.servers.some(s=>approved(s,k).length))caps[k]={...caps[k],listChanged:true};if(caps.resources&&subscriptions&&config.servers.some(s=>approved(s,'subscriptions').length))caps.resources={...caps.resources,subscribe:true};}return caps;
}
export class SubscriptionRegistry{
 constructor(g){this.g=g;this.entries=new Map();}
 forget(x){for(const [uri,e] of this.entries)if(e.x===x)this.entries.delete(uri);}
 reset(){const servers=new Set([...this.entries.values()].map(e=>e.x));this.entries.clear();for(const x of servers)x.conn?.close();}
 async request(method,params,signal){
  if(!['resources/subscribe','resources/unsubscribe'].includes(method))throw err('Unsupported subscription method',-32601);
  if(!plain(params)||Object.keys(params).some(k=>!['uri','_meta'].includes(k))||typeof params.uri!=='string'||!params.uri)throw err('Invalid subscription parameters');checkArguments(params);
  if(!await this.g.checkConfig()||signal?.aborted)throw err('Gateway unavailable',-32000);
  const uri=params.uri,targets=[...this.g.servers.values()].filter(x=>x.s.enabled&&x.s.protocolAccess?.resources?.includes(uri));if(targets.length!==1||!approved(targets[0].s,'subscriptions').includes(uri))throw err('Subscription URI not approved or ambiguous');
  const x=targets[0];if(x.busy)throw err('Server busy',-32000);x.busy=true;
  try{
   await this.g.refresh(x);const conn=x.conn;if(!await this.g.checkConfig()||signal?.aborted||!conn||conn.closed||conn.capabilities?.resources?.subscribe!==true)throw err('Upstream subscriptions unavailable',-32000);
   const existing=this.entries.get(uri);if(existing&&existing.conn!==conn)this.entries.delete(uri);
   const subscribe=method==='resources/subscribe';if(subscribe===this.entries.has(uri))throw err(subscribe?'Already subscribed':'No active subscription');
   if(subscribe&&this.entries.size>=128)throw err('Subscription capacity reached',-32000);
   const p={uri,...reviewedMeta(params,x.s)};if(Buffer.byteLength(JSON.stringify(p))>(x.s.limits?.maxArgumentBytes??262144))throw err('Subscription request exceeds limit');
   try{
    const result=await conn.request(method,p,x.s.limits?.callTimeoutMs??60000,{signal});
    if(!await this.g.checkConfig()||signal?.aborted||conn.closed||x.conn!==conn)throw err('Subscription interrupted; re-subscribe after reconnect',-32000);
    if(!plain(result)||Buffer.byteLength(JSON.stringify(result))>Math.min(MAX_BYTES-4096,x.s.limits?.maxResultBytes??MAX_BYTES))throw err('Invalid or oversized subscription result',-32603);
    if(subscribe)this.entries.set(uri,{x,conn});else this.entries.delete(uri);return result;
   }catch(e){this.forget(x);conn.close();throw e;}
  }finally{x.busy=false;}
 }
 async receive(x,conn,m){
  if(this.g.closed||x.conn!==conn||conn.closed||!x.s.enabled||x.s.transport!=='stdio'||!await this.g.checkConfig()||x.conn!==conn||conn.closed)return;
  const method=m.method;let params;
  if(method==='notifications/resources/updated'){
   const uri=m.params?.uri,e=this.entries.get(uri);if(!e||e.x!==x||e.conn!==conn||!approved(x.s,'subscriptions').includes(uri))return;
   params={uri,...reviewedMeta(m.params,x.s)};
  }else if(method==='notifications/resources/list_changed'||method==='notifications/prompts/list_changed'){
   const kind=method.split('/')[1];if(conn.capabilities?.[kind]?.listChanged!==true||!approved(x.s,kind).length)return;
   const meta=reviewedMeta(m.params,x.s);if(Object.keys(meta).length)params=meta;
  }else return;
  const message={jsonrpc:'2.0',method,...(params?{params}:{})};if(Buffer.byteLength(JSON.stringify(message))>MAX_BYTES-128)return;this.g.protocolNotification(message);
 }
}
