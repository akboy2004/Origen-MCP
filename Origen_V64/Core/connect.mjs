// Local desktop registration. This file is never exposed as an MCP tool.
import {verifyPrivateWindowsFolder} from './desktop-privacy.mjs';
import {remoteHelp} from './remote-help.mjs';
import {options} from './pair.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {createInterface} from 'node:readline/promises';
import {stdin,stdout} from 'node:process';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
const root=path.dirname(fileURLToPath(import.meta.url));
const cli=path.join(root,'local-v55.mjs');
const sha=data=>createHash('sha256').update(data).digest('hex');
const name='origen-v55';
function requireOK(ok,hint){if(!ok)throw new Error(hint);}
function local(p){
 requireOK(path.isAbsolute(p)&&!/[\p{Cc}\p{Cf}\p{Cs}\u2028\u2029]/u.test(p)&&
 (process.platform!=='win32'||/^[a-zA-Z]:[\\/]/.test(p)),'Use a local absolute path.');
 return path.resolve(p);
}
async function folder(dir){
 const st=await fs.lstat(dir);
 requireOK(st.isDirectory()&&!st.isSymbolicLink()&&!path.relative(dir,await fs.realpath(dir))&&
 (process.platform==='win32'||(st.uid===process.getuid()&&!(st.mode&0o022))),
 'Use your own private directory without links or shared write access.');
}
async function existing(file,max=1024*1024){
 let st;
 try{st=await fs.lstat(file);}catch(e){if(e.code==='ENOENT')return null;throw e;}
 requireOK(st.isFile()&&!st.isSymbolicLink()&&st.nlink===1&&st.size<=max&&
   (process.platform==='win32'||(st.uid===process.getuid()&&!(st.mode&0o022))),'Unexpected file type, owner, permission or size.');
 const {readRegular}=await import('./origen-mcp/src/admin.mjs');
 return await readRegular(file,max);
}
function stdio(pair=[],target=cli){
 options(pair);
 return {command:local(process.execPath),args:[local(target),...pair]};
}
export function snippet(pair=[],target=cli){
 const c=stdio(pair,target);
 const name='origen-v'+profileVersion(target);
 return '[mcp_servers.'+name+']\ncommand = '+JSON.stringify(c.command)+'\nargs = '+JSON.stringify(c.args)+'\n';
}
function profileVersion(target){return path.basename(target)==='desktop64.mjs'?'64':path.basename(target)==='desktop63.mjs'?'63':path.basename(target)==='desktop62.mjs'?'62':target===cli?'55':path.basename(target)==='desktop61.mjs'?'61':path.basename(target)==='desktop60.mjs'?'60':'56';}
export function change(old,remove=false,pair=[],target=cli){
 const v=profileVersion(target);
 const name='origen-v'+v,begin='# BEGIN ORIGEN V'+v+' LOCAL',end='# END ORIGEN V'+v+' LOCAL';
 const newline=old.includes('\r\n')?'\r\n':'\n';
 const render=args=>('\n'+begin+'\n'+snippet(args,target)+end+'\n').replaceAll('\n',newline);
 const block=render(pair);
 let previous=render([]),priorArgs=[];
 const index=old.lastIndexOf(newline+begin+newline);
 if(index>=0){
  const value=old.slice(index).split(newline)[4];
  if(!value?.startsWith('args = ['))throw Error('Changed managed block. Review manually.');
  let loaded;
  try{loaded=JSON.parse(value.slice(7));}catch{throw Error('Changed managed block. Review manually.');}
  if(!Array.isArray(loaded))throw Error('Changed managed block. Review manually.');
  priorArgs=loaded.slice(1);previous=render(priorArgs);
 }
 // Preserve all original bytes and avoid interpreting nontrivial TOML inside the installer.
 const present=old.endsWith(previous);
 const rest=present?old.slice(0,-previous.length):old;
 requireOK(!rest.includes(begin)&&!rest.includes(end)&&!rest.toLowerCase().includes(name)&&
  !/"""|'''|\\[uU][a-fA-F0-9]{4}|^\s*["']?mcp_servers["']?\s*=/m.test(rest)&&!rest.includes('\0'),
  'Existing entry or complex TOML. No edits made. Use Export and review the entry manually.');
 if(remove&&!present)return {next:old,state:'absent'};
 if(!remove&&present){
  if(!pair.length||block===previous)return {next:old,state:'already registered'};
  if(previous!==render([])){
   if(!['60','61','62','63','64'].includes(v)||pair.length!==4)throw Error('Existing pairing preserved. Disconnect it before changing tools.');
   for(let i=0;i<priorArgs.length;i+=4){
    if(priorArgs[i+1]!==pair[1])continue;
    if(priorArgs[i+2]===pair[2]&&priorArgs[i+3]===pair[3])return {next:old,state:'already registered'};
    throw Error('Existing port or fingerprint differs. Disconnect before replacing it.');
   }
   return {next:rest+render([...priorArgs,...pair]),state:'paired'};
  }
  return {next:rest+block,state:'paired'};
 }
 return {next:remove?rest:old+block,state:remove?'removed':'registered'};
}
async function writeNew(file,data){
 const f=await fs.open(file,'wx',0o600);
 try{await f.writeFile(data);await f.sync();}finally{await f.close();}
}
export async function registrationState(directory,target){
 const dir=local(directory);
 try{await folder(dir);}catch(e){if(e.code==='ENOENT')return 'absent';throw e;}
 await verifyPrivateWindowsFolder(dir);
 const current=await existing(path.join(dir,'config.toml'));
 if(!current)return 'absent';
 const old=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(current);
 return change(old,true,[],target).state==='removed'?'registered':'absent';
}
export async function register(directory,remove=false,pair=[],target=cli){
 const dir=local(directory);
 requireOK(!inside(root,dir),'Keep the app configuration outside the package.');
 if(!remove){try{await fs.mkdir(dir,{mode:0o700});}catch(e){if(e.code!=='EEXIST')throw e;}}
 else if(!await fs.stat(dir).catch(e=>{if(e.code!=='ENOENT')throw e;}))return {state:'absent'};
 await folder(dir);await verifyPrivateWindowsFolder(dir);
 const file=path.join(dir,'config.toml'),lock=path.join(dir,'.origen-v55.lock');
 const handle=await fs.open(lock,'wx',0o600);
 let tmp;
 try{
  const previous=await existing(file);
  const old=previous?new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(previous):'';
  const {next,state}=change(old,remove,pair,target);
  if(old===next)return {state};
  requireOK(Buffer.byteLength(next)<=1048576,'Configuration is too large.');
  const id=randomUUID();
  const backup=previous?path.join(dir,'config.before-origen-'+id+'.bak'):null;
  if(backup)await writeNew(backup,previous);
  const stage=path.join(dir,'.origen-'+id+'.tmp');
  await writeNew(stage,next);
  tmp=stage;
  await folder(dir);
  const current=await existing(file);
  requireOK(previous?current&&previous.equals(current):current===null,'Settings changed during review. No edits applied.');
  if(previous){await fs.rename(tmp,file);tmp=undefined;}
  else {await fs.link(tmp,file);await fs.unlink(tmp);tmp=undefined;}
  requireOK((await existing(file))?.equals(Buffer.from(next)),'Settings verification incomplete. Inspect the local private backup.');
  return {state,backup};
 }finally{
  if(tmp)await fs.rm(tmp,{force:true}).catch(()=>{});
  await handle.close();await fs.unlink(lock);
 }
}
function inside(base,p){const r=path.relative(base,p);return r!=='..'&&!r.startsWith('..'+path.sep)&&!path.isAbsolute(r);}
export async function exportsOnly(dest){
 const dir=local(dest);
 requireOK(!inside(root,dir),'Choose a private folder outside the package.');
 await fs.mkdir(dir,{mode:0o700});await folder(dir);
 const server=stdio();
 for(const key of ['claude','cursor','generic','vscode','codex']){
  const cfg=key==='vscode'?{servers:{[name]:{type:'stdio',...server}}}:{mcpServers:{[name]:server}};
  await writeNew(path.join(dir,key+(key==='codex'?'.toml':'.json')),key==='codex'?snippet():JSON.stringify(cfg,null,2)+'\n');
 }
 return dir;
}
export function supportedNode(version){
 const [major,minor]=version.split('.').map(Number);
 return major>=24||major===23&&minor>=4||major===22&&minor>=13;
}
export async function verify(){
 requireOK(supportedNode(process.versions.node),'Use Node.js 22.13+, 23.4+ or 24+.');
 const {stdout}=await promisify(execFile)(process.execPath,[path.join(root,'v52_local_test.mjs')],
  {cwd:root,timeout:200000,windowsHide:true,maxBuffer:65536});
 const test=JSON.parse(stdout);
 requireOK(test.passed&&test.probesPassed===8,'Archive or transport check failed.');
 const {Stdio,PROTOCOLS}=await import('./origen-mcp/src/rpc.mjs');
 const c=new Stdio(stdio(),()=>{});
 try{
  const init=await c.request('initialize',{protocolVersion:PROTOCOLS[0],capabilities:{},clientInfo:{name:'origen-setup',version:'55'}},10000);
  requireOK(init.serverInfo.name==='origen-mcp','Unexpected MCP server.');
  c.notify('notifications/initialized');
  const {tools}=await c.request('tools/list',{},10000);
  requireOK(tools.length===4&&tools.every(t=>t.annotations?.readOnlyHint===true),'Unexpected tool list.');
  const call=async name=>c.request('tools/call',{name,arguments:{}},10000);
  const ping=await call('origen_ping'),status=await call('origen_status'),sample=await call('origen_preview_sample');
  requireOK(JSON.parse(ping.content[0].text).status==='connected'&&JSON.parse(status.content[0].text).length===0&&
    sample.content[0].type==='image'&&sample.content[0].mimeType==='image/png'&&
    sha(Buffer.from(sample.content[0].data,'base64'))===sample.structuredContent.sha256,'Diagnostic probe failed.');
  return {verifiedFiles:test.filesVerified,protocolProbes:8,localPing:true,nativePng:true,editors:0,clientSessionVerified:false};
 }finally{c.close();}
}
const home=()=>process.env.CODEX_HOME||path.join(os.homedir(),'.codex');
async function main(){
 let [cmd,dest,...extra]=process.argv.slice(2);
 const choices=['install','check','export','remove','desktop','pair','remote'];
 if(!cmd){
  requireOK(stdin.isTTY,'Use node connect.mjs check or choose an explicit command.');
  console.log('\n  ORIGEN    /    LOCAL MCP    V55\n');
  console.log('  1   Connect Codex / ChatGPT Desktop (shared config)\n  2   Check only\n  3   Export settings for five clients\n  4   Disconnect the local entry\n  5   Show manual Desktop settings\n  6   Pair one trusted local editor status tool\n  7   ChatGPT web / mobile setup check\n');
  console.log('  1, 4 and 6 edit only the origen-v55 block in '+JSON.stringify(path.join(local(home()),'config.toml'))+'.');
  console.log('  An existing config gets a private backup in the same folder. Close the client first.');
  console.log('  Local test profile only. No automatic project, editor, tunnel or account access.');
  const rl=createInterface({input:stdin,output:stdout});
  let answer;
  try{answer=(await rl.question('\n  Select a number or press Enter to cancel > ')).trim();}finally{rl.close();}
  if(!answer)return;
  cmd=choices[Number(answer)-1];
 }
 requireOK(choices.includes(cmd)&&!extra.length&&(!dest||cmd==='export'),'Use install, check, export [absolute new folder], remove, desktop, pair or remote.');
 if(cmd==='remote'){console.log(remoteHelp(process.env));return;}
 if(cmd==='remove'){
  const outcome=await register(home(),true);
  console.log(name+' '+outcome.state+'. Restart your client to close old sessions.');
  if(outcome.backup)console.log('Private backup: '+JSON.stringify(outcome.backup));
  return;
 }
 console.log('Checking package and local MCP connection...');
 const proof=await verify();
 console.log('Local MCP passed. 8/8 protocol checks, ping and image. No editor connected by default.');
 if(cmd==='install'){
  const result=await register(home());
  console.log(name+' '+result.state+'.');
  if(result.backup)console.log('Private backup: '+JSON.stringify(result.backup));
  console.log('Keep this folder in place. Restart the client. Ask it to call origen_ping and origen_preview_sample.');

 }else if(cmd==='desktop'){
  console.log('Name: '+name+'\nType: STDIO\nCommand: '+stdio().command+'\nSingle argument: '+cli);
 }else if(cmd==='export'){
  console.log('Private snippets: '+JSON.stringify(await exportsOnly(dest||path.join(os.homedir(),'Origen-exports-'+randomUUID().slice(0,8)))));
 }else if(cmd==='pair'){
  const {pair}=await import('./pair.mjs');
  const selected=await pair();
  if(selected){
   const info=await register(home(),false,selected);
   if(info.backup)console.log('Private backup: '+JSON.stringify(info.backup));
   console.log('Editor '+info.state+'. Restart your client. The selected route is pinned.');
  }
 }else console.log(JSON.stringify(proof));
}
if(process.argv[1]&&pathToFileURL(path.resolve(process.argv[1])).href===import.meta.url){
 main().catch(e=>{
  console.error(e.code==='EEXIST'?'File or setup lock exists. No overwrite. Check for another running installer.':
   e.code?'Setup stopped. Check private paths, Node 22+, the original extraction and port availability. Use node v52_local_test.mjs for details.':
   (e.message?.slice(0,230)||'Setup stopped.'));
  process.exitCode=2;
 });
}
