// Reviewed public-client authorization-code acquisition and explicit local rotation.
// No discovery, client registration, or replay of an ambiguous refresh.
import http from 'node:http';
import {randomBytes,createHash,timingSafeEqual} from 'node:crypto';
import {plain} from './config.mjs';
import {writeVault,writeOAuthVault,readOAuthVault,writeOAuthVaultUnlocked,withVaultLock} from './vault.mjs';
import {hash} from './policy.mjs';
const callbackPath='/origen/oauth/callback';
const safeAscii=(v,max)=>typeof v==='string'&&v.length>0&&v.length<=max&&/^[\x21-\x7e]+$/.test(v);
export function matchesScope(profile,scope){
 if(scope===undefined)return true;
 if(typeof scope!=='string'||scope.length>8192)return false;
 const parts=scope===''?[]:scope.split(' ');
 return parts.length===profile.scopes.length&&new Set(parts).size===parts.length&&parts.every(x=>profile.scopes.includes(x));
}
function https(v){if(!safeAscii(v,2048)||!v.startsWith('https://')||/[?#@\\]/.test(v))throw Error('Invalid OAuth URL');const u=new URL(v);if(u.protocol!=='https:'||u.username||u.password||u.hash||u.search)throw Error('Reviewed HTTPS OAuth URLs without query or fragment required');return u;}
export function validateOAuthProfile(s,p,{allowEnabled=false}={}){if(s.transport!=='http'||s.enabled&&!allowEnabled||!s.tokenVault)throw Error('Disable the HTTP server and bind its vault first');if(!plain(p)||Object.keys(p).some(k=>!['issuer','authorizationEndpoint','tokenEndpoint','clientId','resource','scopes','redirectPort'].includes(k)))throw Error('Invalid OAuth profile');const issuer=https(p.issuer),auth=https(p.authorizationEndpoint),token=https(p.tokenEndpoint),resource=https(p.resource);if(auth.origin!==issuer.origin||token.origin!==issuer.origin||resource.href!==new URL(s.url).href)throw Error('OAuth endpoints must share reviewed issuer origin and resource must match configured MCP URL');if(!safeAscii(p.clientId,512)||!Array.isArray(p.scopes)||p.scopes.length>32||new Set(p.scopes).size!==p.scopes.length||p.scopes.some(x=>!safeAscii(x,128)||/["\\]/.test(x))||p.redirectPort!==undefined&&(!Number.isInteger(p.redirectPort)||p.redirectPort<0||p.redirectPort>65535))throw Error('Invalid OAuth client, scopes or callback port');return structuredClone(p);}
const equal=(a,b)=>typeof a==='string'&&Buffer.byteLength(a)===Buffer.byteLength(b)&&timingSafeEqual(Buffer.from(a),Buffer.from(b));
export function validateOAuthCallback(url,state,issuer){const p=url.searchParams;for(const k of ['state','iss','code','error'])if(p.getAll(k).length>1)throw Error('Duplicate OAuth response parameter');if(!equal(p.get('state'),state)||p.get('iss')!==issuer)throw Error('OAuth callback state or issuer mismatch');if(p.has('error')||!safeAscii(p.get('code'),4096))throw Error('OAuth authorization declined or invalid');return p.get('code');}
async function boundedJson(res){if(res.status!==200||res.headers.get('content-type')?.split(';')[0].trim().toLowerCase()!=='application/json'){await res.body?.cancel();throw Error('OAuth token exchange failed');}const reader=res.body?.getReader();if(!reader)throw Error('OAuth token response missing');const chunks=[];let n=0;try{for(;;){const {done,value}=await reader.read();if(done)break;n+=value.length;if(n>32768)throw Error('OAuth token response too large');chunks.push(Buffer.from(value));}return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks)));}finally{await reader.cancel().catch(()=>{});}}
export async function acquireOAuth(s,profile,{onUrl,guard=async()=>true,replace=false,fetcher=fetch,timeoutMs=120000,passphrase,storeRefresh=false}={}){const p=validateOAuthProfile(s,profile);if(typeof onUrl!=='function'||!await guard())throw Error('OAuth authorization not permitted');const state=randomBytes(32).toString('base64url'),verifier=randomBytes(48).toString('base64url'),challenge=createHash('sha256').update(verifier).digest('base64url');let callbackHost,redirectUri,done=false,resolve,reject,timer;const received=new Promise((r,j)=>{resolve=r;reject=j;});received.catch(()=>{});const srv=http.createServer((req,res)=>{const send=(status,text)=>{res.writeHead(status,{'content-type':'text/plain; charset=utf-8','cache-control':'no-store','referrer-policy':'no-referrer','x-content-type-options':'nosniff','content-security-policy':"default-src 'none'"});res.end(text);};if(done||req.method!=='GET'||req.headers.host!==callbackHost||!req.url||req.url.length>8192||!req.url.startsWith(callbackPath+'?'))return send(400,'Invalid authorization callback.');let code;try{code=validateOAuthCallback(new URL(req.url,'http://'+callbackHost),state,p.issuer);}catch{send(400,'Authorization response rejected. Return to the terminal.');return;}done=true;send(200,'Authorization response received. Return to the terminal.');resolve(code);});srv.requestTimeout=5000;srv.headersTimeout=5000;srv.maxConnections=8;try{await new Promise((r,j)=>{srv.once('error',j);srv.listen(p.redirectPort??0,'127.0.0.1',r);});callbackHost='127.0.0.1:'+srv.address().port;redirectUri='http://'+callbackHost+callbackPath;timer=setTimeout(()=>reject(Error('OAuth callback expired')),timeoutMs);const url=new URL(p.authorizationEndpoint);url.search=new URLSearchParams({response_type:'code',client_id:p.clientId,redirect_uri:redirectUri,code_challenge:challenge,code_challenge_method:'S256',state,resource:p.resource,...(p.scopes.length?{scope:p.scopes.join(' ')}:{})}).toString();await onUrl(url.href);const code=await received;done=true;srv.closeAllConnections();srv.close();if(!await guard())throw Error('OAuth configuration changed before exchange');const body=new URLSearchParams({grant_type:'authorization_code',client_id:p.clientId,code,redirect_uri:redirectUri,code_verifier:verifier,resource:p.resource});let token;try{token=await boundedJson(await fetcher(p.tokenEndpoint,{method:'POST',headers:{'content-type':'application/x-www-form-urlencoded',accept:'application/json'},body,redirect:'error',signal:AbortSignal.timeout(15000)}));}catch{throw Error('OAuth token exchange failed or response invalid');}if(!plain(token)||typeof token.token_type!=='string'||token.token_type.toLowerCase()!=='bearer'||!safeAscii(token.access_token,8192)||token.expires_in!==undefined&&(!Number.isSafeInteger(token.expires_in)||token.expires_in<=0)||!matchesScope(p,token.scope))throw Error('OAuth token response invalid or required scope not granted');if(!await guard())throw Error('OAuth configuration changed before vault storage');if(storeRefresh){if(!safeAscii(token.refresh_token,8192)||token.refresh_token===token.access_token)throw Error('Provider did not issue a valid refresh token');await writeOAuthVault(s,bundle(p,token),{replace,passphrase});}else await writeVault(s,token.access_token,{replace,passphrase});return {stored:true,server:s.id,expiresInSeconds:token.expires_in??null,refreshStored:storeRefresh};}finally{done=true;clearTimeout(timer);srv.closeAllConnections();srv.close();}}

function bundle(p,t){const expiresAt=t.expires_in===undefined?null:Date.now()+t.expires_in*1000;if(expiresAt!==null&&!Number.isSafeInteger(expiresAt))throw Error('Invalid token expiry');return {accessToken:t.access_token,refreshToken:t.refresh_token,profileHash:hash(p),expiresAt};}
async function rotateLocked(s,p,old,{guard,fetcher,passphrase}){if(!await guard())throw Error('OAuth configuration changed');if(old.profileHash!==hash(p)||!old.refreshToken)throw Error('No usable refresh token for reviewed profile; authorize again');
 // Consume the previous refresh token before the network request, so a crash or ambiguous response cannot silently replay it.
 await writeOAuthVaultUnlocked(s,{...old,refreshToken:null},{replace:true,passphrase});if(!await guard())throw Error('Configuration changed; authorize again');
 let t;try{t=await boundedJson(await fetcher(p.tokenEndpoint,{method:'POST',headers:{'content-type':'application/x-www-form-urlencoded',accept:'application/json'},body:new URLSearchParams({grant_type:'refresh_token',client_id:p.clientId,refresh_token:old.refreshToken,resource:p.resource}),redirect:'error',signal:AbortSignal.timeout(15000)}));}catch{throw Error('Refresh outcome unknown; previous refresh token consumed locally; authorize again');}
 if(!plain(t)||typeof t.token_type!=='string'||t.token_type.toLowerCase()!=='bearer'||!safeAscii(t.access_token,8192)||!safeAscii(t.refresh_token,8192)||t.refresh_token===old.refreshToken||t.access_token===t.refresh_token||t.expires_in!==undefined&&(!Number.isSafeInteger(t.expires_in)||t.expires_in<=0)||!matchesScope(p,t.scope))throw Error('Provider did not return valid rotated credentials; authorize again');if(!await guard())throw Error('Configuration changed after exchange; authorize again');await writeOAuthVaultUnlocked(s,bundle(p,t),{replace:true,passphrase});return {stored:true,server:s.id,expiresInSeconds:t.expires_in??null,refreshStored:true};}
export async function refreshOAuth(s,profile,{guard=async()=>true,fetcher=fetch,passphrase}={}){const p=validateOAuthProfile(s,profile);return withVaultLock(s,async()=>rotateLocked(s,p,await readOAuthVault(s,passphrase),{guard,fetcher,passphrase}));}

// Refresh before dispatch only. A failed exchange consumes the old refresh token and never retries a tool call.
export async function oauthAccessToken(s,{guard,fetcher=fetch,passphrase}={}){
 const policy=s.oauthAutoRefresh;if(!policy||typeof guard!=='function')throw Error('Automatic OAuth refresh requires an explicitly reviewed guarded vault configuration');
 const p=validateOAuthProfile(s,policy.profile,{allowEnabled:true});
 if(!Number.isSafeInteger(policy.leewaySeconds)||policy.leewaySeconds<0||policy.leewaySeconds>300)throw Error('Invalid OAuth refresh leeway');
 const inspect=b=>{if(b.profileHash!==hash(p)||b.expiresAt===null||!b.refreshToken)throw Error('OAuth profile mismatch or unknown token expiry; authorize again');return b.expiresAt>Date.now()+policy.leewaySeconds*1000;};
 if(!await guard())throw Error('OAuth configuration changed');let old=await readOAuthVault(s,passphrase);
 if(inspect(old)){if(!await guard())throw Error('OAuth configuration changed');return old.accessToken;}
 return withVaultLock(s,async()=>{if(!await guard())throw Error('OAuth configuration changed');old=await readOAuthVault(s,passphrase);if(!inspect(old)){await rotateLocked(s,p,old,{guard,fetcher,passphrase});old=await readOAuthVault(s,passphrase);if(old.profileHash!==hash(p)||old.expiresAt===null||old.expiresAt<=Date.now())throw Error('Refreshed token expiry invalid; authorize again');}if(!await guard())throw Error('OAuth configuration changed');return old.accessToken;});
}


// Local operator only. Disable the server first and use a reviewed RFC 7009 endpoint.
// Invalidate local access before sending. Never replay an ambiguous request.
export async function revokeOAuth(s,review,{guard,fetcher=fetch,passphrase}={}){
 if(!plain(review)||Object.keys(review).length!==2||typeof guard!=='function'||s.enabled!==false)
  throw Error('Disable this server and review its OAuth profile and revocation endpoint.');
 const p=validateOAuthProfile(s,review.profile),endpoint=https(review.revocationEndpoint);
 if(endpoint.origin!==https(p.issuer).origin||endpoint.href===https(p.authorizationEndpoint).href||endpoint.href===https(p.tokenEndpoint).href)
  throw Error('Use a distinct issuer-bound revocation endpoint.');
 return withVaultLock(s,async()=>{
  const old=await readOAuthVault(s,passphrase);
  if(old.profileHash!==hash(p)||old.expiresAt===1||await guard()!==true)throw Error('No matching active local bundle.');
  // Store no previous credentials. The tombstone is always expired and cannot refresh.
  await writeOAuthVaultUnlocked(s,{accessToken:'revoked',refreshToken:null,expiresAt:1,profileHash:old.profileHash},{replace:true,passphrase});
  const entries=[['refresh_token',old.refreshToken],['access_token',old.accessToken]].filter(([,token])=>token);
  let acknowledged=0;
  for(const [hint,token] of entries){
   try{
    if(await guard()!==true)break;
    const response=await fetcher(endpoint.href,{method:'POST',headers:{'content-type':'application/x-www-form-urlencoded'},
     body:new URLSearchParams({client_id:p.clientId,token,token_type_hint:hint}),redirect:'error',signal:AbortSignal.timeout(15000)});
    await response.body?.cancel();
    if(response.status===200)acknowledged++;
   }catch{/* Report an unknown outcome without leaking provider errors or credentials. */}
  }
  return {localDisabled:true,providerAcknowledged:acknowledged===entries.length,
   requested:entries.length,acknowledged,providerStateVerified:false};
 });
}
