import {test} from 'node:test';
import assert from 'node:assert/strict';
import os from 'node:os';
import fs from 'node:fs/promises';
import path from 'node:path';
import {hash} from '../src/policy.mjs';
import {validateConfig} from '../src/config.mjs';
import {matchesScope,refreshOAuth,revokeOAuth} from '../src/oauth.mjs';
import {writeOAuthVault,readOAuthVault,readVault} from '../src/vault.mjs';
const profile={issuer:'https://identity.example.org',authorizationEndpoint:'https://identity.example.org/auth',tokenEndpoint:'https://identity.example.org/token',resource:'https://resource.example.org/mcp',clientId:'client',scopes:['read']};
const review={profile,revocationEndpoint:profile.issuer+'/revoke'};
const passphrase='local-synthetic-tests-only';
const guard=async()=>true;
const initial={accessToken:'test-access-60',refreshToken:'test-refresh-60',expiresAt:Date.now()+600000,profileHash:hash(profile)};
async function setup(t){
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'origen-oauth-'));
 t.after(()=>fs.rm(dir,{recursive:true,force:true}));
 const s={id:'test',transport:'http',url:profile.resource,enabled:false,tokenVault:path.join(dir,'token.json'),tools:{}};
 await writeOAuthVault(s,initial,{passphrase});return s;
}
test('requested scope is an exact set if the provider returns it',()=>{
 assert.ok(matchesScope(profile,undefined));assert.ok(matchesScope({scopes:['read','write']},'write read'));
 for(const v of ['','read write','read read',' read','read\twrite','read ',true])assert.equal(matchesScope(profile,v),false);
});
test('broader permissions are refused during rotation',async t=>{
 const s=await setup(t);
 const fetcher=async()=>Response.json({token_type:'Bearer',access_token:'next',refresh_token:'rotated',scope:'read write'});
 await assert.rejects(refreshOAuth(s,profile,{guard,passphrase,fetcher}),/rotated/);
 assert.equal((await readOAuthVault(s,passphrase)).refreshToken,null);
});
test('revocation invalidates both local credentials before requesting provider acknowledgement',async t=>{
 const s=await setup(t),requests=[];
 const fetcher=async (url,opts)=>{
  assert.equal(url,review.revocationEndpoint);assert.equal(opts.redirect,'error');
  await assert.rejects(readVault(s,passphrase),/expired/);
  requests.push([opts.body.get('token_type_hint'),opts.body.get('token')]);
  return new Response(null,{status:200});
 };
 const r=await revokeOAuth(s,review,{guard,passphrase,fetcher});
 assert.deepEqual(requests,[['refresh_token',initial.refreshToken],['access_token',initial.accessToken]]);
 assert.equal(r.providerAcknowledged,true);assert.equal(r.providerStateVerified,false);
 await assert.rejects(revokeOAuth(s,review,{guard,passphrase,fetcher}));
 await assert.rejects(refreshOAuth(s,profile,{guard,passphrase,fetcher}));
 assert.equal(requests.length,2);
});
test('unknown remote outcome stays disabled without echoing provider details',async t=>{
 const s=await setup(t);let calls=0;
 const result=await revokeOAuth(s,review,{guard,passphrase,fetcher:async()=>{calls++;throw Error('private-details');}});
 assert.equal(calls,2);assert.equal(result.providerAcknowledged,false);assert.equal(result.localDisabled,true);
 assert.ok(!JSON.stringify(result).includes('private-details'));await assert.rejects(readVault(s,passphrase));
});
test('revocation guard and target validated before vault writes or HTTP',async t=>{
 const s=await setup(t);let calls=0;const fetcher=async()=>{calls++;};
 for(const revocationEndpoint of ['http://identity.example.org/revoke','https://other.example.org/',profile.tokenEndpoint,profile.authorizationEndpoint,profile.issuer+'/r?x=1']){
  await assert.rejects(revokeOAuth(s,{...review,revocationEndpoint},{guard,passphrase,fetcher}));
 }
 await assert.rejects(revokeOAuth(s,review,{guard:async()=>false,passphrase,fetcher}));
 await assert.rejects(revokeOAuth({...s,enabled:true},review,{guard,passphrase,fetcher}));
 await assert.rejects(revokeOAuth(s,{...review,profile:{...profile,clientId:'other'}},{guard,passphrase,fetcher}));
 assert.equal(calls,0);assert.equal(await readVault(s,passphrase),initial.accessToken);
});
test('no cross-provider fallback when the DPAPI profile is selected',async t=>{
 const s=await setup(t),native={...s,vaultProvider:'dpapi',oauthAutoRefresh:{profile,leewaySeconds:30}};
 validateConfig({servers:[native]});
 await assert.rejects(readOAuthVault(native,passphrase));await assert.rejects(readVault(native,passphrase));
 if(process.platform!=='win32')await assert.rejects(writeOAuthVault(native,initial,{replace:true,passphrase}),/Windows/);
 assert.equal(await readVault(s,passphrase),initial.accessToken);
});
