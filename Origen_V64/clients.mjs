// Desktop registration, one Studio edit at a time and local stdio client.
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {randomUUID} from 'node:crypto';
import {Stdio,PROTOCOLS} from './Core/origen-mcp/src/rpc.mjs';
import {verifyPrivateWindowsFolder} from './Core/desktop-privacy.mjs';

export function desktopFolder(){
 if(process.platform==='win32'){
  if(!process.env.APPDATA || !path.isAbsolute(process.env.APPDATA))throw Error('Open Claude Desktop once under your Windows account.');
  return path.join(process.env.APPDATA,'Claude');
 }
 if(process.platform==='darwin')return path.join(os.homedir(),'Library','Application Support','Claude');
 throw Error('Use Claude Desktop on Windows or macOS. For another stdio client run ORIGEN.cmd export.');
}
const obj=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
export async function registerClaude(folder,target,ask){
 const file=path.join(folder,'claude_desktop_config.json');
 const stat=await fs.lstat(folder).catch(()=>null);
 if(!stat?.isDirectory()||stat.isSymbolicLink()||path.relative(await fs.realpath(folder),folder))throw Error('Open Claude Desktop once. If your client uses another folder, use the export option.');
 if(process.platform==='win32')await verifyPrivateWindowsFolder(folder);
 else if(stat.uid!==process.getuid()||stat.mode&0o022)throw Error('Use a private Claude profile.');
 async function read(){
  const info=await fs.lstat(file).catch(e=>{if(e.code==='ENOENT')return null;throw e});
  if(info===null)return null;
  if(!info.isFile()||info.isSymbolicLink()||info.nlink!==1||info.size>2097152||
   (process.platform!=='win32'&&(info.uid!==process.getuid()||info.mode&0o022)))throw Error('Claude settings need manual review. Use export.');
  return fs.readFile(file,'utf8');
 }
 const bytes=await read();
 const config=bytes===null?{}:JSON.parse(bytes.replace(/^\uFEFF/,''));
 if(!obj(config)||('mcpServers'in config&&!obj(config.mcpServers)))throw Error('Cannot merge Claude settings. Use export.');
 const servers=config.mcpServers??={};
 const entry={command:process.execPath,args:[target]};
 if(Object.hasOwn(servers,'origen-v64')){
  const prior=servers['origen-v64'];
  if(obj(prior)&&prior.command===entry.command&&JSON.stringify(prior.args)===JSON.stringify(entry.args)&&Object.keys(prior).length===2)return 'unchanged';
  throw Error('A different origen-v64 entry already exists. It was preserved. Use export to compare settings.');
 }
 console.log('Close Claude Desktop. Add only origen-v64 to '+JSON.stringify(file)+'?');
 console.log('Claude will see all connected tool metadata and can request actions. You review execution locally.');
 if(await ask('Type ADD to register or press Enter to cancel > ')!=='ADD')return 'cancelled';
 servers['origen-v64']=entry;
 const id=randomUUID(),tmp=file+'.'+id+'.tmp';
 try{
  await fs.writeFile(tmp,JSON.stringify(config,null,2)+'\n',{flag:'wx',mode:0o600});
  if(bytes!==await read())throw Error('Claude settings changed. Try again after closing Claude.');
  if(bytes!==null)await fs.writeFile(file+'.pre-origen-'+id+'.bak',bytes,{flag:'wx',mode:0o600});
  if(bytes===null){await fs.link(tmp,file);}
  else{
   if(bytes!==await read())throw Error('Claude settings changed. Existing changes retained.');
   await fs.rename(tmp,file);
  }
 }finally{await fs.unlink(tmp).catch(()=>{});}
 return 'added';
}

// Only the launcher's Studio has an active lease. An unclean shutdown expires it.
export function singleStudio(q){
 const id=randomUUID();
 q.db.exec(`CREATE TABLE IF NOT EXISTS origen_one64(id INTEGER PRIMARY KEY, owner TEXT, until_ms INTEGER);
 CREATE TRIGGER IF NOT EXISTS origen_one64_insert BEFORE INSERT ON studio61
 WHEN EXISTS(SELECT 1 FROM origen_one64 WHERE id=1 AND until_ms > unixepoch('now')*1000)
 AND EXISTS(SELECT 1 FROM studio61 WHERE state IN ('pending','approved','running','review','released'))
 BEGIN SELECT RAISE(ABORT,'Finish the current Studio request first'); END;`);
 const pulse=q.db.prepare('INSERT OR REPLACE INTO origen_one64 VALUES(1,?,?)');
 const refresh=()=>pulse.run(id,Date.now()+30000);
 refresh();
 const timer=setInterval(()=>{try{refresh()}catch{}},6000);
 timer.unref();
 return ()=>{clearInterval(timer);q.db.prepare('DELETE FROM origen_one64 WHERE owner=?').run(id);};
}
export async function localMCP(site){
 const proc=new Stdio({command:process.execPath,args:[site.target]},()=>{});
 try{
  const init=await proc.request('initialize',{protocolVersion:PROTOCOLS[0],capabilities:{},clientInfo:{name:'origen-chat',version:'64'}});
  if(init.serverInfo?.name!=='origen-mcp'||!PROTOCOLS.includes(init.protocolVersion))throw Error('Unexpected MCP host.');
  proc.notify('notifications/initialized');
  const tools=(await proc.request('tools/list',{})).tools;
  return {
   close:()=>proc.close(),
   tools,
   async call(name,args={}){
    const response=await proc.request('tools/call',{name:'origen_'+name,arguments:args});
    if(response.isError||!obj(response.structuredContent))throw Error('Check the request, tools and pending Studio jobs.');
    return response.structuredContent;
   }
  };
 }catch(e){proc.close();throw e}
}
