// Local Studio only. The preview never launches a pasted program.
import path from 'node:path';
import fs from 'node:fs/promises';
import {randomBytes} from 'node:crypto';
import {definition,discoverHub,registerHub,removeHub,searchHub,hubGroups} from './hub64.mjs';
import {githubPlan,inspectRepository,ConnectError} from './github64.mjs';
import {plain,safeName} from './origen-mcp/src/config.mjs';
import {canonical} from './origen-mcp/src/policy.mjs';

const win=process.platform==='win32';
function check(ok,message){if(!ok)throw new ConnectError(message);}
const clean=s=>typeof s==='string'&&!/[\p{C}]/u.test(s);
function suggested(name){
 const slug=name.toLowerCase().replace(/[^a-z0-9_-]+/g,'-').replace(/^[^a-z0-9]+|-+$/g,'').slice(0,48);
 return safeName(slug)?slug:'my-mcp';
}
function address(raw){
 let url;
 try{url=new URL(raw);}catch{}
 check(clean(raw)&&/^https?:\/\//i.test(raw)&&!/[\\\s?#]/.test(raw)&&url&&!url.username&&!url.password,
  'Paste the MCP endpoint without a username, password, query or fragment. Use an environment variable for authentication.');
 check(url.protocol==='https:'||['127.0.0.1','localhost','[::1]'].includes(url.hostname),
  'Use HTTPS for a remote MCP. Plain HTTP is only available on this PC.');
 return url;
}
async function installed(cmd){
 if(cmd==='node'||cmd==='node.exe')return process.execPath;
 const local=path.isAbsolute(cmd);
 check(local||['uvx','python','python3','py'].includes(cmd),'Use node, python, uvx, npx or the full path to an installed executable.');
 const paths=local?[cmd]:(process.env.PATH||'').split(path.delimiter).filter(s=>path.isAbsolute(s))
  .map(dir=>path.join(dir,cmd+(win?'.exe':'')));
 for(const item of paths){
  try{
   if(win&&!/\.exe$/i.test(item))continue;
   const file=await fs.realpath(item);
   if(!(await fs.stat(file)).isFile())continue;
   await fs.access(file,fs.constants.X_OK);
   return file;
  }catch{}
 }
 throw new ConnectError('Could not find this program. Install its runtime or use the full executable path and try again.');
}
async function npxEntry(){
 const bin=path.dirname(process.execPath);
 for(const name of ['node_modules/npm/bin/npx-cli.js','../lib/node_modules/npm/bin/npx-cli.js','../share/nodejs/npm/bin/npx-cli.js']){
  const item=path.resolve(bin,name);
  try{if((await fs.stat(item)).isFile())return fs.realpath(item);}catch{}
 }
 throw new ConnectError('Install Node.js 24 LTS with npm, then restart Origen.');
}
function unpack(raw){
 if(/^https?:\/\//i.test(raw))return {url:raw};
 if(!raw.startsWith('{')){
  check(!/[\r\n\u0000|;&<>$\x60]/.test(raw),'Paste one command without shell operators. For complex arguments, use JSON.');
  const parts=raw.match(/"[^"]*"|'[^']*'|[^\s"']+/g)||[];
  check(parts.length&&parts.join(' ')===raw.replace(/\s+/g,' '),'Check the quotes or paste command and args as JSON.');
  const [command,...args]=parts.map(s=>/^['"]/.test(s)?s.slice(1,-1):s);
  return {command,args};
 }
 let data;
 try{data=JSON.parse(raw);}catch{throw new ConnectError('Check the JSON. Use double quotes and forward slashes in Windows paths.');}
 check(plain(data),'Paste the configuration for one MCP server.');
 if('mcpServers' in data||'servers' in data){
  const group=data.mcpServers??data.servers;
  check(Object.keys(data).length===1&&plain(group)&&Object.keys(group).length===1,
   'Paste one server at a time. Copy a single entry from mcpServers or servers.');
  const [name,source]=Object.entries(group)[0];
  check(plain(source),'Each MCP entry needs a url or command.');
  data={id:name,...source};
 }
 if('type' in data){
  check(!('transport' in data)&&['stdio','http','streamable-http'].includes(data.type),'Use stdio or Streamable HTTP. Legacy SSE is unsupported.');
  data.transport=data.type==='stdio'?'stdio':'http';delete data.type;
 }
 check(!('headers' in data)&&!('env' in data),'Remove headers and env values. Reference HUB_ environment variables with tokenEnv, apiKeyEnv or envAllow.');
 return data;
}
export async function parseServer(text,name=''){
 check(typeof text==='string'&&text.trim()&&text.length<=16000&&typeof name==='string','Paste one MCP address, GitHub link, command or JSON configuration.');
 const raw=text.trim();
 if(/^https?:\/\/(?:www\.)?github\.com(?:[/:]|$)/i.test(raw)){
  const plan=githubPlan(raw.replace(/^https:\/\/www\.github\.com\//i,'https://github.com/'));
  return {github:plan,id:plan.alias};
 }
 const source=unpack(raw);
 let hint='my-mcp',runner=false;
 if('url' in source){
  const u=address(source.url);
  check(!['github.com','www.github.com'].includes(u.hostname),'For a repository, paste only the GitHub root link in the main field.');
  hint=u.hostname.replace(/^(?:mcp|api|www)\./,'')+(u.port?'-'+u.port:'');
  source.url=u.href;
 }else{
  const cmd=source.command,args=source.args??[];
  check(clean(cmd)&&cmd&&Array.isArray(args)&&args.every(clean),'Use a program name or full executable path and an array of text arguments.');
  check(!args.some(a=>/^(?:--?(?:api[-_]?key|password|token|secret|bearer|authorization)|-H)(?:=|$)/i.test(a)||/^(?:bearer\s|authorization:|ghp_|github_pat_|sk-)/i.test(a)),
   'Remove secrets from the arguments and use environment variable names.');
  for(const arg of args)if(/^https?:\/\//i.test(arg))address(arg);
  const exe=path.basename(cmd).toLowerCase().replace(/\.(exe|cmd)$/,'');
  runner=['npx','uvx'].includes(exe);
  const packageName=args.find(a=>!a.startsWith('-'));
  if(runner){
   check(packageName&&args.indexOf(packageName)<2&&(!args.indexOf(packageName)||(exe==='npx'&&['-y','--yes'].includes(args[0])))&&
    /^(?:@[a-z0-9_.-]+\/)?[a-z0-9][a-z0-9_.-]*(?:@[a-z0-9_.-]+|==[a-z0-9_.-]+)?$/i.test(packageName),
    'Use npx -y package-name or uvx package-name. For other options use a locally installed MCP executable.');
   hint=packageName.split('/').at(-1).split(/@|==/)[0];
  }else hint=packageName?path.basename(packageName).replace(/\.(m?js|cjs|py)$/i,''):exe;
  if(cmd==='npx'||cmd==='npx.cmd'){
   source.command=process.execPath;
   source.args=[await npxEntry(),...(['-y','--yes'].includes(args[0])?args:['-y',...args])];
  }else{
   source.command=await installed(cmd);source.args=args;
  }
 }
 check(!('id' in source)||clean(source.id),'Use a short server name.');
 source.id=name.trim()||suggested(source.id||hint);
 check(safeName(source.id),'Use a name up to 48 characters. Start with a letter or number and use only letters, digits, _ or -.');
 check(!source.cwd||clean(source.cwd),'Check the working folder.');
 try{Object.assign(source,definition(source));}catch{throw new ConnectError('Check the server type and fields. Use a trusted executable without a shell, or a Streamable HTTP URL. Remove inline keys and code evaluation flags.');}
 const variables=[source.apiKeyEnv,source.tokenEnv,...(source.envAllow||[])].filter(Boolean);
 for(const key of variables)check(process.env[key],'Set '+key+' on this PC and restart Origen. Never paste its value here.');
 return {source,runner,id:source.id};
}

const fingerprint=({id,...source})=>canonical(source);
export function manager(q,github){
 const closing=new AbortController();
 let pending,busy=false;
 const active=()=>check(!closing.signal.aborted&&!q.control(),'Studio is paused or closed. Resume Studio before connecting.');
 const available=plan=>{
  const rows=q.db.prepare('SELECT alias,settings FROM sources64').all();
  check(rows.length<50,'The Hub already has 50 servers. Disconnect an unused server first.');
  for(const row of rows){
   if(plan.source&&fingerprint(JSON.parse(row.settings))===fingerprint(plan.source))
    throw new ConnectError('Already saved as '+row.alias+'. Its compatible tools are available now.');
   check(row.alias!==plan.id,plan.github?'This GitHub server is already saved.':'This name is already taken. Enter another name in the optional name field.');
  }
 };
 const failure='Could not connect. Check that the endpoint speaks Streamable HTTP or that the local program supports stdio. Check required permissions and environment variables.';
 return {
  close(){closing.abort();pending=null;},
  list(){return hubGroups(q).map(({server,count,id})=>({server,count,id}));},
  async request(op,data){
   try{
    check(plain(data),'Invalid connection request.');
    if(op==='search'){
     check(safeName(data.server)&&typeof data.query==='string'&&data.query.length<=120&&Number.isInteger(data.offset)&&data.offset>=0&&data.offset<1501,'Check the search text.');
     const page=searchHub(q,data);
     return {total:page.total,next:page.next,tools:page.tools.map(x=>x.tool)};
    }
    active();check(!busy,'Finish the current connection first.');
    if(op==='remove'){
     check(this.list().some(x=>x.server===data.server&&x.id===data.id),'Refresh the saved list and try again.');
     removeHub(q,data.server);return {removed:true};
    }
    busy=true;
    try{
     if(op==='preview'){
      pending=null;
      const plan=await parseServer(data.text,data.name);
      available(plan);
      const resolved=plan.github?await inspectRepository(plan.github.repository,AbortSignal.any([closing.signal,AbortSignal.timeout(24000)])):null;
      active();
      const proof=randomBytes(32).toString('hex');
      pending={plan,resolved,proof,until:q.now()+300000};
      return {details:resolved?.info||plan.source,runner:plan.runner,proof};
     }
     check(op==='confirm'&&pending&&pending.proof===data.proof&&pending.until>q.now(),'Review the connection again. The preview expired or changed.');
     const {plan,resolved}=pending;pending=null;
     available(plan);
     if(resolved)return await github.connectLocal(resolved);
     const scan=await discoverHub(plan.source);
     active();available(plan);
     check(scan.tools.length,'The server replied but it has no compatible tools. Check its MCP tools and input schemas.');
     registerHub(q,scan);
     return {server:plan.id,compatible:scan.tools.length,skipped:scan.skipped};
    }finally{busy=false;}
   }catch(e){return {error:e instanceof ConnectError?e.message:failure};}
  }
 };
}


// Keep the terminal shortcut on the same validation and review path.
export async function pasteInTerminal(q,text,ask){
 const {githubReviews}=await import('./github-review64.mjs');
 const github=githubReviews(q),servers=manager(q,github);
 try{
  const plan=await servers.request('preview',{text});
  if(plan.error){console.log(plan.error);return;}
  console.log(JSON.stringify(plan.details,null,2).replace(/[\p{Cf}\u007f-\u009f]/gu,'?'));
  console.log('Only connect trusted sources. Discovery can run third-party programs on your PC. All compatible tools become available.');
  if(await ask('Type CONNECT to approve or Enter to cancel > ')!=='CONNECT')return;
  const out=await servers.request('confirm',{proof:plan.proof});
  console.log(out.error||('Saved. '+out.server+' has '+out.compatible+' compatible tools. Skipped: '+out.skipped+'.'));
 }finally{servers.close();github.close();}
}
