// Private, per-user copy. Only an explicit local action can change host registration.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {randomUUID} from 'node:crypto';
import {createInterface} from 'node:readline/promises';
import {register,verify,snippet,registrationState} from './connect.mjs';
import {verifyPrivateWindowsFolder,privateTemp} from './desktop-privacy.mjs';
import {readRegular} from './origen-mcp/src/admin.mjs';
import {remoteHelp} from './remote-help.mjs';
import {sha} from './queue56.mjs';
import {Studio as Queue} from './studio61.mjs';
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
 const root=path.join(parent,'OrigenMCP-V64'),core=path.join(root,'Core'),queue=path.join(root,'Queue');
 failUnless(!isInside(source,root),'Keep installation outside the source folder.');
 return {root,core,queue,target:path.join(core,'desktop64.mjs')};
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
async function manifest(from=source){
 const bytes=await readRegular(path.join(from,'SHA256SUMS.txt'));
 const contents=new Map();
 for(const line of bytes.toString().trimEnd().split(/\r?\n/)){
  const parts=/^([a-f0-9]{64})  ([a-zA-Z0-9._/ -]+)$/.exec(line);
  failUnless(parts&&parts[2].split('/').every(p=>p&&p!=='.'&&p!=='..')&&!contents.has(parts[2]),'Invalid package manifest.');
  contents.set(parts[2],parts[1]);
 }
 contents.set('SHA256SUMS.txt',sha(bytes));
 failUnless(contents.has('desktop64.mjs')&&contents.has('install61.mjs'),'Incomplete package.');
 return contents;
}
async function stage(core,copy=false,from=source){
 const expected=await manifest(from);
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
 if(receipt.version!==64||receipt.manifest!==sha(await readRegular(path.join(source,'SHA256SUMS.txt'))))
  throw Object.assign(Error('Different or incomplete installation. Existing copy retained. Close Studio and run ORIGEN.cmd upgrade from the newly extracted V64 folder.'),{upgradeRequired:true});
 await stage(site.core);
 return receipt;
}
export async function stageInstall(site){
 if(await exists(site.root)){await inspectInstall(site);return false;}
 const tmp=await privateTemp(site.root+'.new-');
 try{
  await privateDir(tmp);
  const core=path.join(tmp,'Core'),queue=path.join(tmp,'Queue');
  for(const d of [core,queue]){await fs.mkdir(d,{mode:0o700});await privateDir(d);}
  const files=await stage(core,true);
  new Queue(queue,{create:true}).close();
  const receipt={version:64,files,manifest:sha(await readRegular(path.join(source,'SHA256SUMS.txt')))};
  await fs.writeFile(path.join(tmp,'installation.json'),JSON.stringify(receipt),{flag:'wx',mode:0o600});
  failUnless(!await exists(site.root),'Installation changed while copying.');
  await fs.rename(tmp,site.root);
  return true;
 }catch(e){await fs.rm(tmp,{recursive:true,force:true});throw e;}
}
export async function probe61(target){
 const c=new Stdio({command:process.execPath,args:[target]},()=>{});
 try{
  const hello=await c.request('initialize',{protocolVersion:PROTOCOLS[0],capabilities:{},clientInfo:{name:'origen-v64-local',version:'64'}},15000);
  failUnless(hello.serverInfo.name==='origen-mcp','Unexpected handshake.');
  c.notify('notifications/initialized');
  const tools=(await c.request('tools/list',{},10000)).tools.map(x=>x.name);
  for(const name of ['origen_ping','origen_version','origen_status','origen_preview_sample','origen_preview_request','origen_preview_status','origen_preview_collect','origen_preview_cancel','origen_connection_health','origen_image_request','origen_studio_capabilities','origen_scene_request','origen_metahuman_request','origen_studio_status','origen_studio_cancel','origen_studio_collect','origen_editor_request','origen_editor_catalog','origen_project_open','origen_project_read','origen_project_save','origen_project_history','origen_project_close','origen_find_tools','origen_request_tool','origen_github_connect'])
   failUnless(tools.includes(name),'Required tool missing.');
  const ping=await c.request('tools/call',{name:'origen_ping',arguments:{}},10000);
  failUnless(tools.length===26&&JSON.parse(ping.content[0].text).status==='connected','Unexpected gateway surface.');
  const probe=await c.request('tools/call',{name:'origen_connection_health',arguments:{}},10000);
  failUnless(probe.structuredContent?.desktop===64&&typeof probe.structuredContent.previewsPaused==='boolean','Local queue health unavailable.');
  return tools;
 }finally{c.close();}
}
export async function configure(site,home,args=[]){
 const created=await stageInstall(site);
 await probe61(site.target);
 const result=await register(home,false,args,site.target);
 return {created,...result};
}
async function exports61(site){
 await inspectInstall(site);
 const dir=path.join(os.homedir(),'Origen-V64-exports-'+randomUUID().slice(0,8));
 await fs.mkdir(dir,{mode:0o700});await privateDir(dir);
 const launch={command:process.execPath,args:[site.target]};
 for(const client of ['codex','claude','vscode','cursor','generic','gemini']){
  const value=client==='vscode'?{servers:{'origen-v64':{type:'stdio',...launch}}}:{mcpServers:{'origen-v64':launch}};
  const body=client==='codex'?snippet([],site.target):JSON.stringify(value,null,2);
  await fs.writeFile(path.join(dir,client+(client==='codex'?'.toml':'.json')),body,{mode:0o600,flag:'wx'});
 }
 console.log('Private client settings exported to '+JSON.stringify(dir));
}
export async function disconnect(site,home,retire=false){
 if(await exists(site.root)){
  await privateDir(site.root);await privateDir(site.queue);
  const q=new Queue(site.queue);
  try{
   q.pause(true);
   for(const port of new Set(q.routes().map(r=>r.port)))q.unpair(port);
   const {hubGroups,removeHub}=await import('./hub64.mjs');
   for(const {server} of hubGroups(q))removeHub(q,server);
  }finally{q.close();}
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
// Operator-only maintenance. Never start code from a failed installation.
async function exclusive(site,fn){
 const lock=site.root+'.maintenance';
 await fs.mkdir(lock,{mode:0o700});
 try{return await fn();}finally{await fs.rmdir(lock);}
}
async function offline(site){
 await privateDir(site.root);await privateDir(site.queue);
 failUnless(!isInside(site.root,source),'Run maintenance from the clean extracted ZIP.');
 failUnless(!await exists(path.join(site.queue,'studio61.json')),'Close Studio first. If it crashed, reopen and close Studio before maintenance.');
 const receipt=JSON.parse(await readRegular(path.join(site.root,'installation.json')));
 failUnless(receipt.version===64&&receipt.manifest===sha(await readRegular(path.join(source,'SHA256SUMS.txt'))),'Use the matching, verified extraction for maintenance.');
}
// Only upgrade known V64 releases. The queue, saved Hub,
// client paths and owner identity stay in place. Never coerce unknown versions.
export async function upgradeGithub(site,confirm=ask){
 return exclusive(site,async()=>{
  if(!await exists(site.root))return 'No old install. Launch normally to create one.';
  for(const dir of [site.root,site.core,site.queue])await privateDir(dir);
  const filename=path.join(site.root,'installation.json');
  const receipt=JSON.parse(await readRegular(filename));
  const pin=sha(await readRegular(path.join(source,'SHA256SUMS.txt')));
  if(receipt.manifest===pin){await inspectInstall(site);return 'Already up to date.';}
  const supported=new Set([
   'eb0f0933420eb43178e46ed85fd89b3daebefc5afb61a5558729b37cb56581c5', // Continue
   'eb58544c6a63cb102d49b9bde7304d996c2298885c37483fbd0da5e8fce00b45', // Queue test build
   'aa24f0043fa997de7831a77ee14add0ee21f4a3f5268e0991cbd4a176991f1bc', // Connect MCP preview 2
   '2f23879ce391f1587c3f353be03a901989232fdcea92f717c620ee57fffd9824', // Initial Connect MCP release
   '4e1b3a038417eab81e2aa3c1f5cfca5c7c7b9afd54c62857dc9ff28c79fa3df9'  // GitHub Connect
  ]);
  failUnless(receipt.version===64&&supported.has(receipt.manifest)&&
   sha(await readRegular(path.join(site.core,'SHA256SUMS.txt')))===receipt.manifest,'Use an unmodified, supported V64 installation.');
  const stopped=async()=>failUnless(!isInside(site.root,source)&&!await exists(path.join(site.queue,'studio61.json')),
    'Close Studio, MCP clients and other Origen terminals. Run from the newly extracted folder.');
  await stopped();
  await stage(site.core,false,site.core);
  if(await confirm('Back up the installed Core and apply the V64 update? Close all clients first. Type UPGRADE > ')!=='UPGRADE')
   return 'Cancelled. Existing installation kept.';
  const dir=await privateTemp(site.root+'.before-github-');
  const archived=path.join(dir,'Core'),next=path.join(dir,'next');
  const old=path.join(dir,'installation.json'),fresh=path.join(dir,'next.json');
  await privateDir(dir);await fs.mkdir(next,{mode:0o700});
  const files=await stage(next,true);
  await fs.writeFile(fresh,JSON.stringify({version:64,files,manifest:pin}),{flag:'wx',mode:0o600});
  await stopped();
  let moved=false,swapped=false,active=false,changed=false;
  try{
   await fs.rename(site.core,archived);moved=true;
   await fs.rename(filename,old);swapped=true;
   await fs.rename(next,site.core);active=true;
   await fs.rename(fresh,filename);changed=true;
   await inspectInstall(site);await probe61(site.target);
   return 'Upgraded. Saved MCP connections retained. Backup: '+dir;
  }catch(error){
   if(changed)await fs.rename(filename,fresh);
   if(active)await fs.rename(site.core,next);
   if(swapped)await fs.rename(old,filename);
   if(moved)await fs.rename(archived,site.core);
   throw error;
  }
 });
}
export async function repair(site){
 return exclusive(site,async()=>{
  await offline(site);
  const id=randomUUID().slice(0,12),backup=site.root+'.backup-'+id;
  const temp=await privateTemp(site.root+'.stage-');
  let moved=false,activated=false;
  try{
   await privateDir(temp);await stage(temp,true);
   const q=new Queue(site.queue);
   try{q.pause(true);}finally{q.close();}
   if(await exists(site.core)){
    await privateDir(site.core);
    await fs.rename(site.core,backup);moved=true;
   }
   await fs.rename(temp,site.core);activated=true;
   await inspectInstall(site);await probe61(site.target);
   return {state:'repaired',backup:moved?backup:null,paused:true};
  }catch(error){
   if(activated)await fs.rename(site.core,temp);
   if(moved)await fs.rename(backup,site.core);
   throw error;
  }finally{await fs.rm(temp,{force:true,recursive:true});}
 });
}
export async function uninstall(site,home){
 return exclusive(site,async()=>{
  await offline(site);
  await inspectInstall(site);
  const known=await manifest();
  const info=await disconnect(site,home,true);
  // Never recursively delete the retired directory. Leave user files and Queue intact.
  const core=path.join(info.retained,'Core');
  const folders=new Set([core]);
  for(const [name,pin] of known){
   const f=path.join(core,name);
   failUnless(sha(await readRegular(f,16*1024**2))===pin,'Change detected. Inspect retained files before continuing.');
   await fs.unlink(f);
   for(let dir=path.dirname(f);dir!==core;dir=path.dirname(dir))folders.add(dir);
  }
  for(const dir of [...folders].sort((a,b)=>b.length-a.length))await fs.rmdir(dir);
  return {state:'uninstalled',privateData:info.retained,configBackup:info.backup};
 });
}
async function detect(){
 const windows=process.platform==='win32';
 const dirs=(process.env.PATH||'').split(path.delimiter).filter(x=>path.isAbsolute(x));
 const table={};
 for(const name of ['codex','blender','Unity','UnrealEditor','ollama','lms','claude','gemini','python','python3']){
  table[name]='not found on PATH';
  for(const dir of dirs){
   for(const ext of windows?['.exe','.cmd','.bat']:['']){
    const f=path.join(dir,name+ext);
    if(await fs.stat(f).then(s=>s.isFile(),()=>false)){table[name]='found on PATH';break;}
   }
   if(table[name]==='found on PATH')break;
  }
 }
 return {system:process.platform,arch:process.arch,node:process.versions.node,tools:table};
}
async function maintain(site){
 console.log(JSON.stringify(await detect(),null,2));
 console.log('PATH presence only. No software was launched. Close Studio, Codex, other clients and editors first.');
 console.log('R  Repair from this verified build and keep previous Core as a backup. Jobs will pause.');
 console.log('U  Disconnect and uninstall verified application files. Keep private records, backups and exports.');
 console.log('For a new build, see UPDATE.md. Verify the new ZIP digest independently.');
 const op=await ask('R / U / Enter exits > ');
 if(op==='R'&&await ask('Type REPAIR to confirm > ')==='REPAIR')console.log(await repair(site));
 if(op==='U'&&await ask('Type UNINSTALL to confirm > ')==='UNINSTALL')console.log(await uninstall(site,configHome));
}

export async function main(command=process.argv[2]){
 const site=locations();
 let cmd=command||'menu';
 failUnless(process.argv.length<=3,'Unexpected arguments.');
 if(cmd==='quick'){
  console.log('Origen MCP V64  |  Local Codex setup');
  console.log('Node '+process.versions.node+' ('+process.arch+') at '+JSON.stringify(process.execPath));
  console.log('V64 folder: '+(await exists(site.root)?'present, will verify before reuse':'new')+
    '. Codex config: '+(await exists(path.join(configHome,'config.toml'))?'present, backup before changes':'new')+'.');
  console.log('Close Codex first. This creates '+JSON.stringify(site.root)+' and registers origen-v64 in '+JSON.stringify(path.join(configHome,'config.toml'))+'.');
  console.log('Existing settings are backed up. Run STUDIO.cmd for editor requests. Every change needs local approval. No tunnel or editor is started.');
  const answer=await ask('Connect [Y] / Options [M] / Enter to cancel > ');
  if(!/^[yYmM]$/.test(answer))return;
  cmd=answer.toLowerCase()==='y'?'install':'menu';
 }
 if(cmd==='menu'){
  console.log('\n  ORIGEN MCP    V64    /    Local setup\n');
  console.log('  1   Register in Codex      2   Check only\n  3   Add editor status       4   Disconnect and pause\n  5   Owner service guidance    6   Install for other clients (export only)\n  7   Review previews         8   Pause and cancel all jobs\n  9   Resume new jobs     10  Retire installation\n  11  Studio dashboard        12  Manage approved editor tools\n  13  Project notes and local models     14  Detect, repair or uninstall\n  15  Continue a project across AI models   16  MCP Hub\n  17  ChatGPT Studio          18  Link ChatGPT\n');
  console.log('  Install creates '+JSON.stringify(site.root)+' and registers origen-v64 in '+JSON.stringify(path.join(configHome,'config.toml'))+'.');
  console.log('  Add up to eight trusted ports with option 3, one status tool per port. Disconnect to clear all pairings.');
  console.log('  Close your client before registration or removal. Keep automatic backups private.');
  console.log('  Local clients can queue preview requests. Only the operator can render or release images.');
  const selection=await ask('  Number (Enter cancels) > ');
  if(!selection)return;
  failUnless(/^(?:[1-9]|1[012345678])$/.test(selection),'Choose one menu number.');
  cmd=['install','check','pair','remove','remote','export','review','pause','resume','retire','studio','routes','projects','maintain','session','hub','chatgpt','link'][Number(selection)-1];
 }
 if(cmd==='hub'||cmd==='mcp'){
  if(!process.stdin.isTTY)throw Error('Open Origen in a local terminal.');
  console.log('  Checking local installation...');
  try{
   if(await stageInstall(site))await inspectInstall(site);
  }catch(error){
   if(!error.upgradeRequired||cmd!=='mcp')throw error;
   const result=await upgradeGithub(site);
   console.log(result);
   if(result.startsWith('Cancelled.'))return;
  }
  const q=new Queue(site.queue);
  try{return await (await import('./terminal64.mjs')).connections(q,{once:cmd==='hub'});}
  finally{q.close();}
 }
 if(cmd==='maintain')return maintain(site);
 if(cmd==='session'||cmd==='projects'){
  await inspectInstall(site);
  const {Projects}=await import('./continuity63.mjs');
  const {projectsMenu}=await import('./local63.mjs');
  const q=new Queue(site.queue);
  try{
   if(cmd==='session')return await (await import('./session64.mjs')).sessionMenu(q,new Projects(q),ask)
    .catch(()=>{throw Error('Session stopped. Check provider, project revision, Studio state and scene. Do not repeat uncertain work.');});
   return await projectsMenu(q,new Projects(q),ask);}finally{q.close();}
 }
 if(['chatgpt','standalone','link','unlink'].includes(cmd)){
  await stageInstall(site);
  await inspectInstall(site);
  console.log('Origen MCP V64 ready. No Codex registration.\nTunnel stdio command (use the absolute path)\nnode "'+path.join(site.core,'chatgpt64.mjs')+'"');
  if(cmd==='standalone')return;
  const {link,startLink,unlink}=await import('./link64.mjs');
  if(cmd==='unlink')return unlink(site);
  if(cmd==='link')await link(site,ask);
  const q=new Queue(site.queue);
  const stop=startLink(site);
  try{return await (await import('./panel61.mjs')).runPanel(q,true);}finally{stop();q.close();}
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
  await probe61(site.target);
  return exports61(site);
 }
 if(cmd==='routes'||cmd==='studio'){
  await inspectInstall(site);
  const q=new Queue(site.queue);
  if(cmd==='routes'){
   try{await (await import('./routes61.mjs')).manage(q);}finally{q.close();}
   return;
  }
  try{await (await import('./panel61.mjs')).runPanel(q);}finally{q.close();}
  return;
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
   console.log('Installed V64 tools',await probe61(site.target));
   const q=new Queue(site.queue);
   try{console.log({previewsPaused:q.control()});}finally{q.close();}
  }else{
   const temp=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'Origen-preflight-'));
   try{
    const testSite=locations(temp);
    await stageInstall(testSite);
    console.log('Verified temporary V64 tools',await probe61(testSite.target));
   }finally{
    await fs.rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:150});
   }
  }
  return;
 }
 let args=[];
 if(cmd==='pair'){args=await (await import('./pair.mjs')).pair();if(!args)return;}
 const result=await configure(site,configHome,args);
 console.log('origen-v64 '+result.state+'. Restart Codex. Ask origen-v64 for origen_ping and origen_connection_health (desktop 64).');
 console.log('For editor changes, follow STUDIO_GUIDE.md once in a disposable project. Use STUDIO.cmd for each review session.');
 if(result.backup)console.log('Private backup '+JSON.stringify(result.backup));
 const q=new Queue(site.queue);
 try{if(q.control())console.log('Jobs paused. Open OPTIONS.cmd and select 9 to allow new requests.');}finally{q.close();}
}
if(process.argv[1]&&pathToFileURL(path.resolve(process.argv[1])).href===import.meta.url)
 main().catch(e=>{console.error('Setup stopped. '+(e.code?String(e.code)+'. Check the original ZIP, private folders, Node 22.13+ and installed version.':e.message));process.exitCode=2;});
