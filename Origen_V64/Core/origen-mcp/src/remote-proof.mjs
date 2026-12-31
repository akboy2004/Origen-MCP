// Isolated diagnostic only. Never expose a real gateway or load a user's configuration.
import http from 'node:http';
import {randomBytes,timingSafeEqual} from 'node:crypto';
import {prepareBridgeKit} from './bridge-kit.mjs';
import {guardedConfig} from './config-guard.mjs';
import {Gateway} from './gateway.mjs';
import {serveHttp} from './http-server.mjs';
import {VERSION} from './config.mjs';
const MAX_BODY=16384, MAX_REQUESTS=300;
const failure=()=>({isError:true,content:[{type:'text',text:'Invalid diagnostic arguments or tool unavailable.'}]});
function equal(a,b){if(typeof a!=='string')return false;const x=Buffer.from(a),y=Buffer.from(b);return x.length===y.length&&timingSafeEqual(x,y);}
// No dynamic destination, credentials, project tools, browser origin, or user config.
export async function serveRemoteProof(directory,{reviewed=false,port=8765,ttlMs=600000}={}){
 if(!reviewed)throw Error('Review the anonymous synthetic-only diagnostic and use --reviewed');
 if(!Number.isInteger(port)||port<0||port>65535||!Number.isInteger(ttlMs)||ttlMs<1000||ttlMs>900000)throw Error('Invalid diagnostic port or lifetime');
 const kit=await prepareBridgeKit(directory);
 const {config,guard}=await guardedConfig(kit.config);
 const g=new Gateway(config,{guard});
 let inner,front,timer,closed=false,count=0,active=0;
 const stop=()=>{if(closed)return;closed=true;clearTimeout(timer);front?.closeAllConnections();front?.close();inner?.close();g.close();};
 try{
  const available=await g.list();
  const ping=available.find(t=>t.name==='origen_ping'),echo=available.find(t=>t.name===kit.route);
  if(!ping||!echo)throw Error('Synthetic downstream discovery failed');
  // Hide the challenge from public discovery; pinned original schema is retained inside the Gateway.
  const definition={...echo,annotations:{readOnlyHint:false,destructiveHint:false,idempotentHint:false,openWorldHint:false},inputSchema:{type:'object',properties:{challenge:{type:'string',minLength:48,maxLength:48,description:'One-time challenge printed locally by the owner.'},code:{type:'string',maxLength:256,description:'Exact synthetic sample printed locally.'}},required:['challenge','code'],additionalProperties:false}};
  const allowed=[{...ping,annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false}},definition];
  const facade={get closed(){return g.closed;},capabilities:()=>({tools:{}}),list:async()=>structuredClone(allowed),protocol:async()=>{throw Error('Not supported');},close:()=>g.close(),call:async(name,args,signal)=>{
   if(name==='origen_ping'&&args&&Object.keys(args).length===0)return g.call(name,args,signal);
   if(name!==kit.route||!args||Object.keys(args).length!==2||!equal(args.challenge,kit.challenge)||args.code!==kit.arguments.code)return failure();
   try{const result=await g.call(name,args,signal);return result?.isError?failure():result;}catch{return failure();}
  }};
  const token=randomBytes(32).toString('hex');inner=await serveHttp(facade,{token,maxSessions:8,sessionIdleMs:60000});
  const upstream=new URL(inner.url);
  front=http.createServer({maxHeaderSize:8192},async(req,res)=>{
   const reply=(status)=>{if(!res.destroyed&&!res.headersSent){res.writeHead(status,{'cache-control':'no-store','x-content-type-options':'nosniff'});res.end();}};
   if(closed)return reply(410);
   if(++count>MAX_REQUESTS)return reply(429);
   if(req.url!=='/mcp')return reply(404);
   if(req.headers.host!==`127.0.0.1:${front.address().port}`||req.headers.origin)return reply(403);
   if(!['POST','DELETE','GET'].includes(req.method))return reply(405);
   if(active>=8)return reply(429);
   active++;
   let proxy;
   const disconnected=()=>{proxy?.destroy();};res.once('close',disconnected);
   try{
    const chunks=[];let size=0;
    for await(const chunk of req){size+=chunk.length;if(size>MAX_BODY){reply(413);return;}chunks.push(chunk);}
    if(res.destroyed)return;
    const body=Buffer.concat(chunks);
    if(req.method!=='POST'&&body.length)return reply(400);
    const headers={authorization:'Bearer '+token,'content-length':String(body.length)};
    for(const key of ['content-type','accept','mcp-session-id','mcp-protocol-version'])if(typeof req.headers[key]==='string')headers[key]=req.headers[key];
    await new Promise(resolve=>{
     proxy=http.request(upstream,{method:req.method,headers,timeout:15000},r=>{
      if(res.destroyed){r.destroy();return resolve();}
      const out={'cache-control':'no-store','x-content-type-options':'nosniff'};
      for(const key of ['content-type','mcp-session-id','allow'])if(r.headers[key]!==undefined)out[key]=r.headers[key];
      res.writeHead(r.statusCode,out);r.on('error',()=>{res.destroy();resolve();});r.on('end',resolve);r.on('close',resolve);r.pipe(res);
     });proxy.on('error',()=>{reply(502);if(res.headersSent&&!res.writableEnded)res.destroy();resolve();});proxy.on('timeout',()=>proxy.destroy());proxy.end(body);
    });
   }catch{reply(400);}finally{active--;res.removeListener('close',disconnected);}
  });
  front.maxConnections=16;front.requestTimeout=10000;front.headersTimeout=5000;front.keepAliveTimeout=3000;
  await new Promise((resolve,reject)=>{front.once('error',reject);front.listen(port,'127.0.0.1',resolve);});
  timer=setTimeout(stop,ttlMs);
  const url=`http://127.0.0.1:${front.address().port}/mcp`;
  return {url,close:stop,instructions:{version:VERSION,url,expiresAt:new Date(Date.now()+ttlMs).toISOString(),anonymousSyntheticOnly:true,publicExposureStarted:false,hostVerified:false,engineVerified:false,receipt:kit.receipt,route:kit.route,challenge:kit.challenge,arguments:kit.arguments,prompt:`Call the actual MCP tool ${kit.route} exactly once with arguments ${JSON.stringify(kit.arguments)}. Return its original structuredContent receiptId and code. Do not simulate execution.`,note:'Only a synthetic receipt can be written. Never tunnel the full gateway or dashboard. The owner must verify the host tool trace and local receipt.'}};
 }catch(e){stop();throw e;}
}
