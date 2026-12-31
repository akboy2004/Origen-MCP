// Private, per-user copy. Only an explicit local action can change host registration.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {randomUUID} from 'node:crypto';
import {createInterface} from 'node:readline/promises';
import {register,verify,snippet,registrationState} from './connect.mjs';
import {verifyPrivateWindowsFolder} from './desktop-privacy.mjs';
import {readRegular} from './origen-mcp/src/admin.mjs';
import {remoteHelp} from './remote-help.mjs';
import {Queue,sha} from './queue56.mjs';
import {Stdio,PROTOCOLS} from './origen-mcp/src/rpc.mjs';
const source=path.dirname(fileURLToPath(import.meta.url));
const base=process.platform==='win32'?process.env.LOCALAPPDATA:os.homedir();
const configHome=process.env.CODEX_HOME||path.join(os.homedir(),'.codex');
function failUnless(ok,message){if(!ok)throw Error(message);}
function isInside(parent,candidate){
 const r=path.relative(parent,candidate);
 return !r||(!r.startsWith('..'+path.sep)&&r!=='..'&&!path.isAbsolute(r));
}
export function locations(parent=base){
 failUnless(parent&&path.isAbsolute(parent)&&!/[\p{Cc}\p{Cf}]/u.test(parent)&&(process.platform!=='win32'||/^[a-z]:[\\/]/i.test(parent)),'Use a private local folder.');
 const root=path.join(parent,'OrigenMCP-V60'),core=path.join(root,'Core'),queue=path.join(root,'Queue');
 failUnless(!isInside(source,root),'Keep installation outside the source folder.');
 return {root,core,queue,target:path.join(core,'desktop60.mjs')};
}
async function exists(file){
 try{await fs.lstat(file);return true;}catch(e){if(e.code==='ENOENT')return false;throw e;}
}
async function privateDir(dir){
 const s=await fs.lstat(dir);
 failUnless(s.isDirectory()&&!s.isSymbolicLink()&&!path.relative(dir,await fs.realpath(dir))&&
  (process.platform==='win32'||(s.uid===process.getuid()&&!(s.mode&0o077))),'Private local folder required.');
 await verifyPrivateWindowsFolder(dir);
}
async function manifest(){
 const bytes=await readRegular(path.join(source,'SHA256SUMS.txt'));
 const contents=new Map();
 for(const line of bytes.toString().trimEnd().split(/\r?\n/)){
  const parts=/^([a-f0-9]{64})  ([a-zA-Z0-9._/ -]+)$/.exec(line);
  failUnless(parts&&parts[2].split('/').every(p=>p&&p!=='.'&&p!=='..')&&!contents.has(parts[2]),'Invalid package manifest.');
  contents.set(parts[2],parts[1]);
 }
 contents.set('SHA256SUMS.txt',sha(bytes));
 failUnless(contents.has('desktop60.mjs')&&contents.has('install60.mjs'),'Incomplete package.');
 return contents;
}
async function stage(core,copy=false){
 const expected=await manifest();
 // Finish all in-flight file tasks before cleaning up a failed stage.
 const all=[...expected];
 const processEntry=async ([name,pin])=>{
  const file=path.join(core,name);
  if(copy){
   const bytes=await readRegular(path.join(source,name),16*1024**2);
   failUnless(sha(bytes)===pin,'Source changed.');
   await fs.mkdir(path.dirname(file),{recursive:true,mode:0o700});
   await fs.writeFile(file,bytes,{mode:0o600,flag:'wx'});
  }
  failUnless(sha(await readRegular(file,16*1024**2))===pin,'Installed files differ. Use a clean versioned folder.');
 };
 for(let i=0;i<all.length;i+=8){
  const results=await Promise.allSettled(all.slice(i,i+8).map(processEntry));
  const failure=results.find(r=>r.status==='rejected');
  if(failure)throw failure.reason;
 }
 async function walk(folder){
  for(const child of await fs.readdir(folder,{withFileTypes:true})){
   const file=path.join(folder,child.name);
   failUnless(!child.isSymbolicLink(),'Installed links are not allowed.');
   if(child.isDirectory())await walk(file);
   else failUnless(child.isFile()&&expected.has(path.relative(core,file).split(path.sep).join('/')),'Unrecognized installed file. Inspect locally.');
  }
 }
 await walk(core);
 return expected.size;
}
export async function inspectInstall(site){
 for(const folder of [site.root,site.core,site.queue])await privateDir(folder);
 const receipt=JSON.parse(await readRegular(path.join(site.root,'installation.json')));
 failUnless(receipt.version===60&&receipt.manifest===sha(await readRegular(path.join(source,'SHA256SUMS.txt'))),'Different or incomplete installation. Existing copy retained.');
 await stage(site.core);
 return receipt;
}
export async function stageInstall(site){
 if(await exists(site.root)){await inspectInstall(site);return false;}
 const tmp=site.root+'.new-'+randomUUID();
 await fs.mkdir(tmp,{mode:0o700});
 try{
  await privateDir(tmp);
  const core=path.join(tmp,'Core'),queue=path.join(tmp,'Queue');
  for(const d of [core,queue]){await fs.mkdir(d,{mode:0o700});await privateDir(d);}
  const files=await stage(core,true);
  new Queue(queue,{create:true}).close();
  const receipt={version:60,files,manifest:sha(await readRegular(path.join(source,'SHA256SUMS.txt')))};
  await fs.writeFile(path.join(tmp,'installation.json'),JSON.stringify(receipt),{flag:'wx',mode:0o600});
  failUnless(!await exists(site.root),'Installation changed while copying.');
  await fs.rename(tmp,site.root);
  return true;
 }catch(e){await fs.rm(tmp,{recursive:true,force:true});throw e;}
}
export async function probe60(target){
 const c=new Stdio({command:process.execPath,args:[target]},()=>{});
 try{
  const hello=await c.request('initialize',{protocolVersion:PROTOCOLS[0],capabilities:{},clientInfo:{name:'origen-v60-local',version:'60'}},15000);
  failUnless(hello.serverInfo.name==='origen-mcp','Unexpected handshake.');
  c.notify('notifications/initialized');
  const tools=(await c.request('tools/list',{},10000)).tools.map(x=>x.name);
  for(const name of ['origen_ping','origen_version','origen_status','origen_preview_sample','origen_preview_request','origen_preview_status','origen_preview_collect','origen_preview_cancel','origen_connection_health','origen_image_request'])
   failUnless(tools.includes(name),'Required tool missing.');
  const ping=await c.request('tools/call',{name:'origen_ping',arguments:{}},10000);
  failUnless(tools.length===10&&JSON.parse(ping.content[0].text).status==='connected','Unexpected gateway surface.');
  const probe=await c.request('tools/call',{name:'origen_connection_health',arguments:{}},10000);
  failUnless(probe.structuredContent?.desktop===60&&typeof probe.structuredContent.previewsPaused==='boolean','Local queue health unavailable.');
  return tools;
 }finally{c.close();}
}
export async function configure(site,home,args=[]){
 const created=await stageInstall(site);
 await probe60(site.target);
 const result=await register(home,false,args,site.target);
 return {created,...result};
}
async function exports60(site){
 await inspectInstall(site);
 const dir=path.join(os.homedir(),'Origen-V60-exports-'+randomUUID().slice(0,8));
 await fs.mkdir(dir,{mode:0o700});await privateDir(dir);
 const launch={command:process.execPath,args:[site.target]};
 for(const client of ['codex','claude','vscode','cursor','generic']){
  const value=client==='vscode'?{servers:{'origen-v60':{type:'stdio',...launch}}}:{mcpServers:{'origen-v60':launch}};
  const body=client==='codex'?snippet([],site.target):JSON.stringify(value,null,2);
  await fs.writeFile(path.join(dir,client+(client==='codex'?'.toml':'.json')),body,{mode:0o600,flag:'wx'});
 }
 console.log('Private client settings exported to '+JSON.stringify(dir));
}
export async function disconnect(site,home,retire=false){
 if(await exists(site.root)){
  await privateDir(site.root);await privateDir(site.queue);
  const q=new Queue(site.queue);
  try{q.pause(true);}finally{q.close();}
 }
 const result=await register(home,true,[],site.target);
 if(retire&&await exists(site.root)){
  await inspectInstall(site);
  const dest=site.root+'.retired-'+randomUUID().slice(0,8);
  await fs.rename(site.root,dest);
  result.retained=dest;
 }
 return result;
}
async function ask(prompt){
 if(!process.stdin.isTTY)throw Error('Local terminal required.');
 const ui=createInterface({input:process.stdin,output:process.stdout});
 try{return (await ui.question(prompt)).trim();}finally{ui.close();}
}
export async function main(){
 const site=locations();
 let cmd=process.argv[2]||'menu';
 failUnless(process.argv.length<=3,'Unexpected arguments.');
 if(cmd==='quick'){
  console.log('Origen MCP V60  |  Local Codex setup');
  console.log('Close Codex first. This creates '+JSON.stringify(site.root)+' and registers origen-v60 in '+JSON.stringify(path.join(configHome,'config.toml'))+'.');
  console.log('Existing settings are backed up. Images require local approval. No tunnel or editor is started.');
  const answer=await ask('Connect [Y] / Options [M] / Enter to cancel > ');
  if(!/^[yYmM]$/.test(answer))return;
  cmd=answer.toLowerCase()==='y'?'install':'menu';
 }
 if(cmd==='menu'){
  console.log('\n  ORIGEN MCP    V60    /    Local setup\n');
  console.log('  1   Install and connect    2   Check only\n  3   Add editor status       4   Disconnect and pause\n  5   ChatGPT web / mobile    6   Install for other clients (export only)\n  7   Review previews         8   Pause and cancel previews\n  9   Resume new previews     10  Retire installation\n');
  console.log('  Install creates '+JSON.stringify(site.root)+' and registers origen-v60 in '+JSON.stringify(path.join(configHome,'config.toml'))+'.');
  console.log('  Add up to eight trusted ports with option 3, one status tool per port. Disconnect to clear all pairings.');
  console.log('  Close your client before registration or removal. Keep automatic backups private.');
  console.log('  Local clients can queue preview requests. Only the operator can render or release images.');
  const selection=await ask('  Number (Enter cancels) > ');
  if(!selection)return;
  failUnless(/^(?:[1-9]|10)$/.test(selection),'Choose one menu number.');
  cmd=['install','check','pair','remove','remote','export','review','pause','resume','retire'][Number(selection)-1];
 }
 if(cmd==='remote'){console.log(remoteHelp(process.env));return;}
 if(cmd==='remove'||cmd==='retire'){
  const info=await disconnect(site,configHome,cmd==='retire');
  console.log('Registration '+info.state+'. Restart the client. Other versions are unchanged.');
  if(info.retained)console.log('Private files retained in '+JSON.stringify(info.retained));
  return;
 }
 if(cmd==='pause'||cmd==='resume'){
  await privateDir(site.root);await privateDir(site.queue);
  const q=new Queue(site.queue);try{console.log(q.pause(cmd==='pause'));}finally{q.close();}
  return;
 }
 if(cmd==='export'){
  await verify();
  await stageInstall(site);
  await probe60(site.target);
  return exports60(site);
 }
 if(cmd==='review'){
  await inspectInstall(site);
  const {review}=await import('./review56.mjs');return review(site);
 }
 failUnless(['install','pair','check'].includes(cmd),'Choose a menu action.');
 console.log('Checking package and 8 local protocol combinations...');
 const proof=await verify();
 if(cmd==='check'){
  console.log(proof);
  if(await exists(site.root)){
   await inspectInstall(site);
   console.log('Codex registration',await registrationState(configHome,site.target));
   console.log('Installed V60 tools',await probe60(site.target));
   const q=new Queue(site.queue);
   try{console.log({previewsPaused:q.control()});}finally{q.close();}
  }else{
   const temp=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'Origen-preflight-'));
   try{
    const testSite=locations(temp);
    await stageInstall(testSite);
    console.log('Verified temporary V60 tools',await probe60(testSite.target));
   }finally{
    await fs.rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:150});
   }
  }
  return;
 }
 let args=[];
 if(cmd==='pair'){args=await (await import('./pair.mjs')).pair();if(!args)return;}
 const result=await configure(site,configHome,args);
 console.log('origen-v60 '+result.state+'. Restart the client and call origen_ping.');
 if(result.backup)console.log('Private backup '+JSON.stringify(result.backup));
 const q=new Queue(site.queue);
 try{if(q.control())console.log('Previews paused. Open OPTIONS.cmd and select 9 to allow new requests.');}finally{q.close();}
}
if(process.argv[1]&&pathToFileURL(path.resolve(process.argv[1])).href===import.meta.url)
 main().catch(e=>{console.error('Setup stopped. '+(e.code?String(e.code)+'. Check the original ZIP, private folders, Node 22.13+ and installed version.':e.message));process.exitCode=2;});
