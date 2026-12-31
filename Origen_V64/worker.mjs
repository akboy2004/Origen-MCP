// Single tenant. The VPC Service must point only to this user's authenticated
// FastMCP gateway at 127.0.0.1:8767 on the machine running cloudflared.
const routes=new Map([
 ['/.well-known/oauth-authorization-server',['GET','HEAD','OPTIONS']],
 ['/.well-known/oauth-protected-resource/mcp',['GET','HEAD','OPTIONS']],
 ['/authorize',['GET','HEAD','POST']],
 ['/auth/callback',['GET','HEAD']],
 ['/consent',['GET','HEAD','POST']],
 ['/register',['POST','OPTIONS']],
 ['/token',['POST','OPTIONS']],
 ['/mcp',['GET','HEAD','POST','DELETE']]
]);
const empty=status=>new Response(null,{status,headers:{'Cache-Control':'no-store'}});
export default {
 async fetch(request,env){
  const url=new URL(request.url);
  if(url.protocol!=='https:'||url.origin!==env.ORIGEN_PUBLIC_URL||url.port||url.username||url.password)return empty(403);
  if(!routes.has(url.pathname))return empty(404);
  if(!routes.get(url.pathname).includes(request.method))return empty(405);
  if(request.headers.has('upgrade'))return empty(403);
  if(Number(request.headers.get('Content-Length')||0)>131072)return empty(413);
  // Keep Origin so the owner's OriginGuard can enforce it. Never forward
  // provider identity headers or follow redirects on the visitor's behalf.
  const headers=new Headers();
  for(const key of ['accept','content-type','origin','authorization','mcp-session-id','mcp-protocol-version','last-event-id','access-control-request-headers','access-control-request-method']){
   const value=request.headers.get(key);
   if(value!==null)headers.set(key,value);
  }
  if(['/consent','/authorize','/auth/callback'].includes(url.pathname)&&request.headers.has('Cookie'))headers.set('Cookie',request.headers.get('Cookie'));
  try{
   // VPC binding determines the destination. URL host supplies the public Host header.
   url.protocol='http:';
   const options={method:request.method,headers,redirect:'manual'};
   if(request.body){options.body=request.body;options.duplex='half';}
   const upstream=await env.ORIGEN_OWNER.fetch(new Request(url,options));
   const response=new Response(upstream.body,upstream);
   response.headers.set('Cache-Control','no-store');
   response.headers.set('Referrer-Policy','no-referrer');
   response.headers.set('X-Content-Type-Options','nosniff');
   return response;
  }catch{return empty(503);}
 }
};
