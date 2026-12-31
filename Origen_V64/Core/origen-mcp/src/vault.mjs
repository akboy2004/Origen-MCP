// Local encrypted token files. Not an OS-native keychain; master passphrase is supplied by the host.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash,randomBytes,scrypt,createCipheriv,createDecipheriv} from 'node:crypto';
import {dpapi,dpapiEntropy} from './dpapi.mjs';
import {promisify} from 'node:util';
const derive=promisify(scrypt);
export const MASTER_ENV='ORIGEN_VAULT_PASSPHRASE';
const aad=s=>Buffer.from(JSON.stringify(['origen-token-v1',s.id,new URL(s.url).href]));
const validToken=t=>typeof t==='string'&&t.length>0&&t.length<=8192&&/^[\x21-\x7e]+$/.test(t);
function password(p){if(typeof p!=='string'||p.length<16||p.length>1024)throw Error('Vault requires a 16–1024 character master passphrase');return p;}
function decode(s,n){if(typeof s!=='string'||!(/^[0-9a-f]+$/).test(s)||s.length!==2*n)throw Error('Invalid vault envelope');return Buffer.from(s,'hex');}
async function keyFor(p,salt){return derive(password(p),salt,32,{N:32768,r:8,p:1,maxmem:64*1024*1024});}
export async function sealToken(s,token,p=process.env[MASTER_ENV]){if(!validToken(token))throw Error('Invalid bearer token');const salt=randomBytes(16),iv=randomBytes(12),key=await keyFor(p,salt);try{const c=createCipheriv('aes-256-gcm',key,iv);c.setAAD(aad(s));const body=Buffer.concat([c.update(token,'utf8'),c.final()]);return {version:1,salt:salt.toString('hex'),iv:iv.toString('hex'),tag:c.getAuthTag().toString('hex'),body:body.toString('hex')};}finally{key.fill(0);}}
export async function unsealToken(s,v,p=process.env[MASTER_ENV]){if(!v||v.version!==1||typeof v.body!=='string'||v.body.length<2||v.body.length>16384||v.body.length%2||!(/^[0-9a-f]+$/).test(v.body))throw Error('Invalid vault envelope');const salt=decode(v.salt,16),iv=decode(v.iv,12),tag=decode(v.tag,16),key=await keyFor(p,salt);try{const c=createDecipheriv('aes-256-gcm',key,iv);c.setAAD(aad(s));c.setAuthTag(tag);const token=Buffer.concat([c.update(Buffer.from(v.body,'hex')),c.final()]).toString('utf8');if(!validToken(token))throw Error();return token;}catch{throw Error('Vault unlock failed or token binding changed');}finally{key.fill(0);}}
export async function readVault(s,p){const {readRegular}=await import('./admin.mjs');const st=await fs.lstat(s.tokenVault);if(process.platform!=='win32'&&(st.mode&0o077))throw Error('Vault file permissions must be owner-only');const raw=await readRegular(s.tokenVault,65536);let v;try{v=JSON.parse(raw.toString('utf8'));}catch{throw Error('Invalid vault envelope');}if(s.vaultProvider==='dpapi'&&v.version===4){
 const b=await unsealOAuth(s,v,p);
 if(b.expiresAt!==null&&Date.now()>=b.expiresAt)throw Error('OAuth access token expired');
 return b.accessToken;
}if(s.vaultProvider==='dpapi'){if(v.version!==2||typeof v.body!=='string'||v.body.length>32768||!(/^[A-Za-z0-9+/]+={0,2}$/).test(v.body))throw Error('Invalid DPAPI vault envelope');const raw=Buffer.from(v.body,'base64');if(raw.toString('base64')!==v.body)throw Error('Invalid DPAPI vault envelope');const out=await dpapi('unprotect',raw,dpapiEntropy(s));try{const token=out.toString('utf8');if(!validToken(token))throw Error('Invalid bearer token');return token;}finally{out.fill(0);}}if(v.version===3){const b=await unsealOAuth(s,v,p);if(b.expiresAt!==null&&Date.now()>=b.expiresAt)throw Error('OAuth access token expired; refresh locally before restarting the gateway');return b.accessToken;}return unsealToken(s,v,p);}
export async function writeVault(s,token,options={}){return withVaultLock(s,()=>writeVaultUnlocked(s,token,options));}
async function writeVaultUnlocked(s,token,{replace=false,passphrase}={}){if(!s.tokenVault||s.transport!=='http')throw Error('HTTP vault binding required');const file=s.tokenVault;if(!validToken(token))throw Error('Invalid bearer token');let v;if(s.vaultProvider==='dpapi'){const data=Buffer.from(token);try{v={version:2,body:(await dpapi('protect',data,dpapiEntropy(s))).toString('base64')};}finally{data.fill(0);}}else v=await sealToken(s,token,passphrase);await fs.mkdir(path.dirname(file),{recursive:true,mode:0o700});const data=JSON.stringify(v)+'\n';if(!replace){await fs.writeFile(file,data,{flag:'wx',mode:0o600});return;}
 // Rotation requires an existing readable, bound token and uses an atomic rename.
 await verifyExistingVault(s,passphrase);const tmp=file+'.'+randomBytes(12).toString('hex')+'.tmp';try{await fs.writeFile(tmp,data,{flag:'wx',mode:0o600});await fs.rename(tmp,file);}finally{await fs.rm(tmp,{force:true});}}
export async function readTokenInput(stream){if(stream.isTTY)throw Error('Provide token via redirected stdin from a trusted secret source; no command-line token');let size=0;const chunks=[];for await(const chunk of stream){const b=Buffer.from(chunk);size+=b.length;if(size>8194)throw Error('Token input too large');chunks.push(b);}const token=Buffer.concat(chunks).toString('utf8').replace(/\r?\n$/,'');if(!validToken(token))throw Error('Invalid bearer token');return token;}

// Version 3: atomic encrypted OAuth bundle. A distinct AAD domain prevents token-envelope substitution.
const oauthAad=s=>Buffer.from(JSON.stringify(['origen-oauth-v3',s.id,new URL(s.url).href]));
function validBundle(b){return b&&Object.keys(b).length===4&&validToken(b.accessToken)&&(b.refreshToken===null||validToken(b.refreshToken))&&typeof b.profileHash==='string'&&/^[0-9a-f]{64}$/.test(b.profileHash)&&(b.expiresAt===null||Number.isSafeInteger(b.expiresAt)&&b.expiresAt>0);}
async function sealOAuth(s,b,p=process.env[MASTER_ENV]){if(!validBundle(b))throw Error('Invalid OAuth bundle');
 if(s.vaultProvider==='dpapi'){
  const bytes=Buffer.from(JSON.stringify(b));
  try{
   if(bytes.length>20000)throw Error('OAuth bundle too large');
   const sealed=await dpapi('protect',bytes,oauthEntropy(s));
   try{
    if(sealed.length>24576)throw Error('Protected bundle too large');
    return {version:4,body:sealed.toString('base64')};
   }finally{sealed.fill(0);}
  }finally{bytes.fill(0);}
 }
 if(Buffer.byteLength(JSON.stringify(b))>20000)throw Error('OAuth bundle too large');
 const salt=randomBytes(16),iv=randomBytes(12),key=await keyFor(p,salt),data=Buffer.from(JSON.stringify(b));try{const c=createCipheriv('aes-256-gcm',key,iv);c.setAAD(oauthAad(s));const body=Buffer.concat([c.update(data),c.final()]);return {version:3,salt:salt.toString('hex'),iv:iv.toString('hex'),tag:c.getAuthTag().toString('hex'),body:body.toString('hex')};}finally{key.fill(0);data.fill(0);}}
const oauthEntropy=s=>createHash('sha256').update(JSON.stringify(['origen-oauth-dpapi-v4',s.id,new URL(s.url).href])).digest();
async function unsealOAuth(s,v,p=process.env[MASTER_ENV]){
 if(s.vaultProvider==='dpapi'){
  if(v.version!==4||typeof v.body!=='string'||v.body.length>32768||!/^[A-Za-z0-9+/]+={0,2}$/.test(v.body))throw Error('Invalid protected OAuth bundle');
  const raw=Buffer.from(v.body,'base64');
  if(raw.toString('base64')!==v.body)throw Error('Invalid protected OAuth encoding');
  const bytes=await dpapi('unprotect',raw,oauthEntropy(s));
  try{
   const b=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
   if(!validBundle(b))throw Error();
   return b;
  }catch{throw Error('Invalid protected OAuth data');}finally{bytes.fill(0);}
 }
 if(v.version!==3||typeof v.body!=='string'||v.body.length<2||v.body.length>40000||v.body.length%2||!(/^[0-9a-f]+$/).test(v.body))throw Error('Invalid OAuth vault envelope');const key=await keyFor(p,decode(v.salt,16));let bytes;try{const c=createDecipheriv('aes-256-gcm',key,decode(v.iv,12));c.setAAD(oauthAad(s));c.setAuthTag(decode(v.tag,16));bytes=Buffer.concat([c.update(Buffer.from(v.body,'hex')),c.final()]);const b=JSON.parse(bytes.toString('utf8'));if(!validBundle(b))throw Error();return b;}catch{throw Error('OAuth vault unlock failed or binding changed');}finally{key.fill(0);bytes?.fill(0);}}
async function envelope(s){const {readRegular}=await import('./admin.mjs');const st=await fs.lstat(s.tokenVault);if(!st.isFile()||st.nlink!==1||process.platform!=='win32'&&(st.mode&0o077))throw Error('Vault must be a private regular file');return JSON.parse((await readRegular(s.tokenVault,65536)).toString('utf8'));}
export async function readOAuthVault(s,p){return unsealOAuth(s,await envelope(s),p);}
async function verifyExistingVault(s,p){const v=await envelope(s);if(v.version===3||v.version===4){await unsealOAuth(s,v,p);return;}await readVault(s,p);}
export async function withVaultLock(s,fn){if(!s.tokenVault||s.transport!=='http')throw Error('HTTP vault binding required');await fs.mkdir(path.dirname(s.tokenVault),{recursive:true,mode:0o700});const lock=s.tokenVault+'.lock';let h;try{h=await fs.open(lock,'wx',0o600);}catch(e){if(e.code==='EEXIST')throw Error('Vault busy or stale lock; review locally');throw e;}try{return await fn();}finally{await h.close();await fs.unlink(lock);}}
// Caller holds the vault lock; verify existing ciphertext before replacement, including expired bundles.
export async function writeOAuthVaultUnlocked(s,b,{replace=false,passphrase}={}){const v=await sealOAuth(s,b,passphrase),data=JSON.stringify(v)+'\n';if(!replace){await fs.writeFile(s.tokenVault,data,{flag:'wx',mode:0o600});return;}await verifyExistingVault(s,passphrase);const tmp=s.tokenVault+'.'+randomBytes(12).toString('hex')+'.tmp';try{const h=await fs.open(tmp,'wx',0o600);try{await h.writeFile(data);await h.sync();}finally{await h.close();}await fs.rename(tmp,s.tokenVault);}finally{await fs.rm(tmp,{force:true});}}
export async function writeOAuthVault(s,b,options={}){return withVaultLock(s,()=>writeOAuthVaultUnlocked(s,b,options));}
