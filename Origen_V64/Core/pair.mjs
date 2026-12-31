// Explicit reviewed loopback status routes. Never try successive ports or send credentials.
import {Gateway} from './origen-mcp/src/gateway.mjs';
import {validateConfig} from './origen-mcp/src/config.mjs';
import {checkSchema} from './origen-mcp/src/policy.mjs';
import {createInterface} from 'node:readline/promises';
const names=['origen_ping','origen_status','origen_blender_status','get_status','get_editor_status','get_scene_info','get_project_info','list_toolsets','get_blender_status','ping'];
function route(port,tool,pin,id){
 if(typeof port!=='string'||!/^\d{4,5}$/.test(port)||String(Number(port))!==port||Number(port)<1024||Number(port)>65535)
  throw Error('Enter your known loopback port from 1024 to 65535.');
 const server={id,transport:'http',url:'http://127.0.0.1:'+port+'/mcp',enabled:true,tools:{},pins:{},limits:{discoveryTimeoutMs:5000,callTimeoutMs:12000}};
 if(tool!==undefined||pin!==undefined){
  if(!names.includes(tool)||typeof pin!=='string'||!/^[0-9a-f]{64}$/.test(pin))throw Error('Invalid tool or fingerprint.');
  server.tools[tool]='read';server.pins[tool]=pin;
 }
 return server;
}
export function config(port,tool,pin){
 return validateConfig({servers:[route(port,tool,pin,'editor')]});
}
export function options(args){
 if(args.length===0)return {servers:[]};
 if(args.length%4||args.length>32)throw Error('Choose up to eight different local ports.');
 const ports=new Set(),servers=[];
 for(let i=0;i<args.length;i+=4){
  const [flag,port,tool,pin]=args.slice(i,i+4);
  if(flag!=='--paired'||ports.has(port)||typeof tool!=='string'||typeof pin!=='string')throw Error('Invalid or duplicate local pairing.');
  ports.add(port);
  servers.push(route(port,tool,pin,i===0?'editor':'editor'+(i/4+1)));
 }
 return validateConfig({servers});
}
export async function discover(port){
 const gateway=new Gateway(config(port));
 try{
  await gateway.discover();
  const server=gateway.status()[0];
  if(server.status!=='connected')throw Error('Cannot connect. Check your local MCP port, /mcp endpoint and authentication. No settings changed.');
  return server.tools.filter(t=>{
   const a=t.original.annotations;
   if(!t.schemaSupported||!names.includes(t.upstream)||a?.readOnlyHint!==true||a?.destructiveHint===true)return false;
   try{checkSchema(t.inputSchema,{});return true;}catch{return false;}
  }).map(t=>({tool:t.upstream,pin:t.fingerprint}));
 }finally{gateway.close();}
}
export async function pair(){
 if(!process.stdin.isTTY)throw Error('Use interactive pairing.');
 const rl=createInterface({input:process.stdin,output:process.stdout});
 try{
  console.log('Only use a trusted local Streamable HTTP editor at 127.0.0.1. Entering a port requests tool metadata. No tool will run during discovery.');
  const port=(await rl.question('Known /mcp port (blank cancels) > ')).trim();
  if(!port)return null;
  const tools=await discover(port);
  if(!tools.length)throw Error('No supported read-only status tools. Keep the diagnostic profile, or use advanced manual review.');
  const {tool,pin}=tools.sort((a,b)=>names.indexOf(a.tool)-names.indexOf(b.tool))[0];
  console.log('Diagnostic only. This automatic read can reveal scene names. Use HUB.cmd for reviewed MCP tools.');
  console.log(tool,pin);
  if((await rl.question('Type CONNECT to register this status check > ')).trim()!=='CONNECT')return null;
  if(!(await discover(port)).some(x=>x.tool===tool&&x.pin===pin))throw Error('The tool changed. Start again.');
  return ['--paired',port,tool,pin];
 }finally{rl.close();}
}
