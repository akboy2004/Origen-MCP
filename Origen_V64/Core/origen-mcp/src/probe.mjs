import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {Stdio,PROTOCOLS} from './rpc.mjs';
import {VERSION} from './config.mjs';
// A real child process handshake; never pretends to be ChatGPT or another host.
export async function probe(entry,{file,reviewed=false,protocol=PROTOCOLS[0]}={}){
 if(!PROTOCOLS.includes(protocol))throw Error('Unsupported probe protocol');
 let temp,client;const started=Date.now();try{
 if(reviewed){if(!file)throw Error('Reviewed probe requires a config path');await fs.access(file);}else{temp=await fs.mkdtemp(path.join(os.tmpdir(),'origen-probe-'));file=path.join(temp,'config.json');await fs.writeFile(file,JSON.stringify({servers:[]}),{mode:0o600,flag:'wx'});}
 client=new Stdio({command:process.execPath,args:[entry,'serve','--no-dashboard','--config',file]},()=>{});
 const handshake=await client.request('initialize',{protocolVersion:protocol,capabilities:{},clientInfo:{name:'origen-local-probe',version:VERSION}},15000);
 if(handshake?.serverInfo?.name!=='origen-mcp'||handshake?.protocolVersion!==protocol)throw Error('Unexpected handshake');client.notify('notifications/initialized');
 const response=await client.request('tools/list',{},60000);const names=response.tools.map(t=>t.name);for(const name of ['origen_ping','origen_version','origen_status'])if(!names.includes(name))throw Error('Missing diagnostic tool');
 const invoke=async name=>{const r=await client.request('tools/call',{name,arguments:{}},5000);if(r.isError)throw Error('Probe call failed');return JSON.parse(r.content[0].text);};
 const ping=await invoke('origen_ping'),version=await invoke('origen_version'),status=await invoke('origen_status');if(ping.status!=='connected'||version.version!==VERSION||!Array.isArray(status))throw Error('Invalid diagnostic response');
 return {passed:true,transport:'stdio',client:'origen-local-probe',hostVerified:false,protocol:handshake.protocolVersion,version:version.version,platform:version.platform,toolCount:names.length,configuredServers:reviewed?status:[],allConfiguredServersConnected:status.every(s=>!s.enabled||s.status==='connected'),elapsedMs:Date.now()-started};
 }finally{client?.close();if(temp)await fs.rm(temp,{recursive:true,force:true});}
}
