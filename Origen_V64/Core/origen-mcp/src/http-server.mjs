import {modernDispatch,modernRequest} from './modern-server.mjs';
import http from 'node:http';
import {randomBytes,timingSafeEqual} from 'node:crypto';
import {MAX_BYTES,PROTOCOLS,UpstreamRpcError,parseWire} from './rpc.mjs';
import {Requests,validId} from './server.mjs';
import {progressRelay,validProgressToken} from './progress.mjs';
import {VERSION,plain} from './config.mjs';
// Local legacy Streamable HTTP. Optional same-owner multi-session transport; no OAuth or public bind.
export async function serveHttp(gateway,{port=0,token,maxSessions=1,sessionIdleMs=900000,notifications=false,modern=false}={}){
 if(typeof modern!=='boolean'||modern&&(maxSessions!==1||notifications))throw Error('Modern HTTP is stateless; do not combine legacy session or notification flags');
 if(typeof token!=='string'||token.length<32||token.length>256||!/^[A-Za-z0-9._~-]+$/.test(token))throw Error('Set a strong ORIGEN_HTTP_TOKEN (32–256 safe ASCII characters)');
 if(!Number.isInteger(port)||port<0||port>65535)throw Error('Invalid HTTP port');
 if(!Number.isInteger(maxSessions)||maxSessions<1||maxSessions>8||!Number.isInteger(sessionIdleMs)||sessionIdleMs<1000||sessionIdleMs>3600000||typeof notifications!=='boolean')throw Error('Invalid session settings');
 let origin,ended=false,inFlight=0;const sessions=new Map();
 const dispose=(id)=>{const state=sessions.get(id);if(!state)return; sessions.delete(id);state.requests.close();state.stream?.end();if(maxSessions===1)gateway.subscriptions?.reset();};
 const expire=()=>{const now=Date.now();for(const [id,s] of sessions)if(!s.stream&&!s.requests.active.size&&now-s.touched>=sessionIdleMs)dispose(id);};
 const timer=setInterval(expire,Math.min(sessionIdleMs,30000));timer.unref();
 const previousChanged=gateway.changed,previousProtocolNotification=gateway.protocolNotification;
 const publish=message=>{for(const s of sessions.values()){if(!s.ready||!s.stream)continue;const event='event: message\ndata: '+JSON.stringify(message)+'\n\n';if(s.stream.writableLength+Buffer.byteLength(event)>MAX_BYTES){s.stream.destroy();continue;}s.stream.write(event);}};
 const notify=()=>publish({jsonrpc:'2.0',method:'notifications/tools/list_changed'});
 if(notifications){gateway.changed=notify;gateway.protocolNotification=publish;}
 const expected=Buffer.from('Bearer '+token);
 const server=http.createServer(async(req,res)=>{
  let streaming=false;const sendEvent=data=>{if(res.destroyed||res.writableEnded)return;const event='event: message\ndata: '+JSON.stringify(data)+'\n\n';if(Buffer.byteLength(event)>MAX_BYTES||res.writableLength+Buffer.byteLength(event)>MAX_BYTES*2){res.destroy();return;}res.write(event);};
  const reply=(status,data,extra={})=>{if(res.destroyed||res.writableEnded)return;if(streaming){if(data!==undefined)sendEvent(data);return res.end();}res.writeHead(status,{'cache-control':'no-store','x-content-type-options':'nosniff',...(data===undefined?{}:{'content-type':'application/json'}),...extra});res.end(data===undefined?undefined:JSON.stringify(data));};
  const error=(id,code,message,status=200)=>reply(status,{jsonrpc:'2.0',id,error:{code,message}});
  try{
   const headers=req.headersDistinct;
   if(Object.keys(headers).some(k=>k.startsWith('x-forwarded-')||['forwarded','x-real-ip'].includes(k))||
      ['host','origin','authorization','mcp-session-id','mcp-protocol-version','content-type','accept'].some(k=>headers[k]?.length>1))return reply(400);
   if(req.url!=='/mcp')return reply(404);
   if(req.headers.host!==new URL(origin).host||(req.headers.origin!==undefined&&req.headers.origin!==origin))return reply(403);
   const actual=Buffer.from(req.headers.authorization??'');if(actual.length!==expected.length||!timingSafeEqual(actual,expected))return reply(401,undefined,{'www-authenticate':'Bearer'});
   if(ended||gateway.closed)return reply(410);
   expire();const session=req.headers['mcp-session-id'];const state=sessions.get(session);
   if(modern&&req.method!=='POST')return reply(405,undefined,{allow:'POST'});
   if(req.method==='GET'){
    if(!notifications)return reply(405,undefined,{allow:'POST, DELETE'});if(!state)return reply(404);if(req.headers['mcp-protocol-version']!==state.version||!state.ready)return reply(400);
    if(!req.headers.accept?.split(',').some(x=>x.trim().split(';')[0]==='text/event-stream'))return reply(406);if(req.headers['last-event-id']!==undefined)return reply(400);if(state.stream)return reply(409);
    state.stream=res;res.writeHead(200,{'content-type':'text/event-stream','cache-control':'no-store','x-content-type-options':'nosniff'});res.flushHeaders();res.write(': connected\n\n');const heartbeat=setInterval(()=>{if(res.writableLength>MAX_BYTES)res.destroy();else res.write(': heartbeat\n\n');},15000);heartbeat.unref();res.once('close',()=>{clearInterval(heartbeat);if(state.stream===res)state.stream=null;state.touched=Date.now();});return;
   }
   if(req.method==='DELETE'){if(!state)return reply(404);if(req.headers['mcp-protocol-version']!==state.version)return reply(400);dispose(session);if(maxSessions===1){ended=true;gateway.close();}return reply(204);}
   if(req.method!=='POST')return reply(405,undefined,{allow:'POST, DELETE'});
   if(req.headers['content-type']?.split(';')[0].trim().toLowerCase()!=='application/json')return reply(415);
   if(inFlight>=32)return reply(429);inFlight++;
   try{
    let n=0;const parts=[];for await(const chunk of req){n+=chunk.length;if(n>MAX_BYTES)return reply(413);parts.push(chunk);}let m;try{m=parseWire(new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(parts)));}catch{return error(null,-32700,'Parse error',400);}
    if(!plain(m)||m.jsonrpc!=='2.0'||typeof m.method!=='string'||!m.method||Object.hasOwn(m,'result')||Object.hasOwn(m,'error')||(m.params!==undefined&&!plain(m.params)))return error(null,-32600,'Invalid request',400);
    const id=m.id;if(id!==undefined&&!validId(id))return error(null,-32600,'Invalid id',400);
    if(modern){if(id===undefined)return error(null,-32600,'Modern request ID required',400);const c=new AbortController();const disconnected=()=>{if(!res.writableEnded)c.abort();};res.once('close',disconnected);try{modernRequest(m,req.headers);let relay;const token=m.params._meta.progressToken;if(m.method==='tools/call'&&validProgressToken(token)&&req.headers.accept?.split(',').some(x=>x.trim().split(';')[0]==='text/event-stream')){streaming=true;res.writeHead(200,{'content-type':'text/event-stream','cache-control':'no-store','x-content-type-options':'nosniff'});res.flushHeaders();relay=progressRelay(token,p=>{if(!c.signal.aborted)sendEvent({jsonrpc:'2.0',method:'notifications/progress',params:p});},{includeMessage:true});}const result=await modernDispatch(gateway,m,c.signal,relay,req.headers);if(c.signal.aborted)return reply(204);return reply(200,{jsonrpc:'2.0',id,result});}catch(e){if(c.signal.aborted)return reply(204);if(e instanceof UpstreamRpcError)return reply(200,{jsonrpc:'2.0',id,error:e.payload});return error(id,-32603,'Gateway request failed');}finally{res.removeListener('close',disconnected);}}
    if(m.method==='initialize'){
      if(id===undefined||req.headers['mcp-session-id']||typeof m.params?.protocolVersion!=='string'||!m.params.protocolVersion)return error(id??null,-32600,'Already initialized or invalid request',400);
      if(sessions.size>=maxSessions)return error(id,-32000,'Session capacity reached',429);
      const newId=randomBytes(32).toString('hex'),version=PROTOCOLS.includes(m.params?.protocolVersion)?m.params.protocolVersion:PROTOCOLS[0];sessions.set(newId,{version,ready:false,requests:new Requests(),touched:Date.now(),stream:null});
      const capabilities=gateway.capabilities({notifications,subscriptions:notifications&&maxSessions===1});if(notifications)capabilities.tools={...capabilities.tools,listChanged:true};
      return reply(200,{jsonrpc:'2.0',id,result:{protocolVersion:version,capabilities,serverInfo:{name:'origen-mcp',version:VERSION}}},{'mcp-session-id':newId});
    }
    if(!state||sessions.get(session)!==state)return reply(404);
    if(req.headers['mcp-protocol-version']!==state.version)return reply(400);state.touched=Date.now();const requests=state.requests;
    if(id===undefined){if(m.method==='notifications/initialized')state.ready=true;if(m.method==='notifications/cancelled'&&state.ready&&validId(m.params?.requestId))requests.cancel(m.params.requestId);return reply(202);}
    const c=requests.begin(id);if(!c)return reply(409);const disconnected=()=>{if(!res.writableEnded)c.abort();};res.once('close',disconnected);try{let result;if(m.method==='ping')result={};else if(!state.ready)return error(id,-32000,'Not initialized');else if(m.method==='tools/list')result={tools:await gateway.list()};else if(m.method==='tools/call'&&typeof m.params?.name==='string'){let relay;const progressToken=m.params._meta?.progressToken;if(validProgressToken(progressToken)&&req.headers.accept?.split(',').some(x=>x.trim().split(';')[0]==='text/event-stream')){streaming=true;res.writeHead(200,{'content-type':'text/event-stream','cache-control':'no-store','x-content-type-options':'nosniff'});res.flushHeaders();relay=progressRelay(progressToken,p=>{if(!c.signal.aborted)sendEvent({jsonrpc:'2.0',method:'notifications/progress',params:p});},{includeMessage:true});}result=await gateway.call(m.params.name,m.params.arguments??{},c.signal,relay,m.params._meta);}else if(m.method==='tools/call')return error(id,-32602,'Tool name required');else if(['resources/subscribe','resources/unsubscribe'].includes(m.method)){if(!notifications||maxSessions!==1||!state.stream)return error(id,-32000,'Subscriptions require single-session notification stream');result=await gateway.subscription(m.method,m.params??{},c.signal);}else if(['resources/list','resources/templates/list','resources/read','prompts/list','prompts/get','completion/complete'].includes(m.method))result=await gateway.protocol(m.method,m.params??{},c.signal);else return error(id,-32601,'Method not supported');
    if(c.signal.aborted)return reply(204);const envelope={jsonrpc:'2.0',id,result};if(Buffer.byteLength(JSON.stringify(envelope))>MAX_BYTES-128)return error(id,-32603,'Gateway response too large');return reply(200,envelope);}catch(e){if(c.signal.aborted)return reply(204);if(e instanceof UpstreamRpcError)return reply(200,{jsonrpc:'2.0',id,error:e.payload});return error(id,-32603,'Gateway request failed');}finally{res.removeListener('close',disconnected);requests.end(id);state.touched=Date.now();}
   }finally{inFlight--;}
  }catch{return reply(400);}
 });server.requestTimeout=15000;server.headersTimeout=5000;
 try{await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(port,'127.0.0.1',resolve);});}catch(e){clearInterval(timer);if(notifications&&gateway.changed===notify)gateway.changed=previousChanged;if(notifications&&gateway.protocolNotification===publish)gateway.protocolNotification=previousProtocolNotification;throw e;}origin=`http://127.0.0.1:${server.address().port}`;
 return {url:origin+'/mcp',close:()=>{ended=true;clearInterval(timer);for(const id of sessions.keys())dispose(id);if(notifications&&gateway.changed===notify)gateway.changed=previousChanged;if(notifications&&gateway.protocolNotification===publish)gateway.protocolNotification=previousProtocolNotification;gateway.close();server.closeAllConnections();server.close();}};
}
