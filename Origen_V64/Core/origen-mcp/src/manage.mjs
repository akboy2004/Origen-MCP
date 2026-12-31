import fs from 'node:fs/promises';
import path from 'node:path';
import {randomBytes} from 'node:crypto';
import {loadConfig,validateConfig,plain} from './config.mjs';
// All configuration writes require explicit local CLI invocation, never a model tool.
export async function editConfig(file,mutate){
 file=path.resolve(file);await fs.mkdir(path.dirname(file),{recursive:true,mode:0o700});
 const lock=file+'.lock';const handle=await fs.open(lock,'wx',0o600);let tmp;
 try{const c=await loadConfig(file);await mutate(c);validateConfig(c);tmp=file+'.'+randomBytes(12).toString('hex')+'.tmp';const data=JSON.stringify(c,null,2)+'\n';if(Buffer.byteLength(data)>1024*1024)throw Error('Configuration size limit');await fs.writeFile(tmp,data,{flag:'wx',mode:0o600});await fs.rename(tmp,file);return c;}
 finally{if(tmp)await fs.rm(tmp,{force:true});await handle.close();await fs.unlink(lock);}
}
export function addServer(c,s){if(!plain(s))throw Error('Expected server object');if(c.servers.some(x=>x.id===s.id))throw Error('Server already exists');const allowed=['id','transport','command','args','cwd','envAllow','url','tokenEnv','tokenVault','vaultProvider','limits'];const out=Object.fromEntries(Object.entries(s).filter(([k])=>allowed.includes(k)));c.servers.push({...out,enabled:false,tools:{},pins:{}});}
export function serverById(c,id){const s=c.servers.find(x=>x.id===id);if(!s)throw Error('Unknown server');return s;}
export function setEnabled(c,id,enabled){serverById(c,id).enabled=enabled;}
export function setPolicy(c,id,tool,mode,digest){const s=serverById(c,id);if(typeof tool!=='string'||!tool||['__proto__','constructor','prototype'].includes(tool))throw Error('Invalid tool');if(!['read','approve','deny'].includes(mode))throw Error('Invalid policy');s.pins??={};if(mode==='deny'){delete s.tools[tool];delete s.pins[tool];return;}if(!/^[0-9a-f]{64}$/.test(digest??''))throw Error('Exact reviewed fingerprint required');s.tools[tool]=mode;s.pins[tool]=digest;}
export function clientConfig(client,entry,file,node=process.execPath){const args=[entry,'serve','--config',path.resolve(file)];const stdio={command:node,args};if(['generic','claude','cursor'].includes(client))return {mcpServers:{'origen-mcp':stdio}};if(client==='vscode')return {servers:{'origen-mcp':{type:'stdio',...stdio}}};if(client==='codex')return '[mcp_servers.origen-mcp]\ncommand = '+JSON.stringify(node)+'\nargs = '+JSON.stringify(args)+'\n';throw Error('Unsupported client');}
export function importClientServer(c,doc,key,id=key){if(!plain(doc))throw Error('Invalid client config');const map=doc.mcpServers??doc.servers;if(!plain(map)||!Object.hasOwn(map,key)||!plain(map[key]))throw Error('Unknown client server');const source=map[key];if(source.env&&Object.keys(source.env).length||source.headers&&Object.keys(source.headers).length)throw Error('Client config contains environment variables or headers; review and configure credentials separately');if(source.command){if(source.type&&source.type!=='stdio')throw Error('Unsupported client transport');addServer(c,{id,transport:'stdio',command:source.command,args:source.args??[],cwd:source.cwd});}else if(source.url){if(source.type&&!['http','streamable-http'].includes(source.type))throw Error('Unsupported client transport');addServer(c,{id,transport:'http',url:source.url});}else throw Error('Missing command or URL');}
