// Explicit opt-in release feed. Only verified, newer builds are passed to the offline installer.
import {verify,createPublicKey,createHash} from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve,join,isAbsolute} from 'node:path';
import {mkdtemp,rm,writeFile} from 'node:fs/promises';
import {spawn} from 'node:child_process';

function check(ok){if(!ok)throw Error('Update metadata or package rejected.');}
export function verifyRelease(raw,keyPin,current=64,now=Date.now()){
 const {payload,signature,key}=JSON.parse(raw);
 check(typeof payload==='string'&&typeof signature==='string'&&typeof key==='string'&&raw.length<=8192);
 const der=Buffer.from(key,'base64');
 check(createHash('sha256').update(der).digest('hex')===keyPin);
 const pk=createPublicKey({key:der,type:'spki',format:'der'});
 check(pk.asymmetricKeyType==='ed25519'&&verify(null,Buffer.from(payload,'utf8'),pk,Buffer.from(signature,'base64')));
 const data=JSON.parse(payload);
 check(data.product==='Origen MCP'&&Number.isSafeInteger(data.version)&&data.version<=99999&&data.version>=current);
 check(Number.isSafeInteger(data.expires)&&data.expires>now&&data.expires<=now+31*86400000);
 check(/^[a-f0-9]{64}$/.test(data.sha256)&&Number.isSafeInteger(data.bytes)&&data.bytes>0&&data.bytes<=128*1024**2);
 return data;
}
async function read(url,limit){
 const response=await fetch(url,{redirect:'error',credentials:'omit',signal:AbortSignal.timeout(90000)});
 check(response.status===200&&response.body);
 const chunks=[];let n=0;
 for await(const chunk of response.body){n+=chunk.length;check(n<=limit);chunks.push(chunk);}
 return Buffer.concat(chunks);
}
export async function fetchUpdate(feed,keyPin,load=read){
 const url=new URL(feed);
 check(url.protocol==='https:'&&!url.username&&!url.password&&!url.hash&&!url.search&&/^[a-f0-9]{64}$/.test(keyPin));
 const meta=verifyRelease((await load(url,8192)).toString('utf8'),keyPin);
 if(meta.version===64)return null;
 const archive=await load(new URL('Origen_MCP_V'+meta.version+'.zip',url),meta.bytes);
 check(archive.length===meta.bytes&&createHash('sha256').update(archive).digest('hex')===meta.sha256);
 return {meta,archive};
}
async function update(){
 const [feed,keyPin,folder,mode]=process.argv.slice(2);
 check(process.argv.length<=6&&folder&&isAbsolute(folder)&&(mode===undefined||mode==='--install'));
 const release=await fetchUpdate(feed,keyPin);
 if(!release){console.log('Version 64 is current.');return;}
 const {meta,archive}=release;
 const dir=await mkdtemp(join(folder,'.verified-'));
 try{
  const file=join(dir,'release.zip');
  await writeFile(file,archive,{flag:'wx',mode:0o600});
  const python=process.platform==='win32'?'python':'python3';
  const params=['-B',fileURLToPath(new URL('update63.py',import.meta.url)),file,'--destination',folder,'--sha256',meta.sha256,'--version',String(meta.version)];
  if(mode)params.push(mode);
  const child=spawn(python,params,{stdio:'inherit',shell:false});
  await new Promise((ok,no)=>{child.once('error',no);child.once('exit',code=>code===0?ok():no(Error('Stage failed.')));});
 }finally{await rm(dir,{recursive:true,force:true});}
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url)
 update().catch(()=>{console.error('Update stopped. Check trusted feed, public key pin, package, destination and runtime.');process.exitCode=2;});
