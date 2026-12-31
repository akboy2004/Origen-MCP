// Optional independent SDK v2 client smoke test. Never installs packages automatically.
// Only run after reviewing the locally installed official SDK package and dependencies.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {VERSION} from '../src/config.mjs';
const emit=r=>console.log(JSON.stringify(r,null,2));
async function main(){
  // Distinguish missing package from an installed-but-broken SDK import.
  try{import.meta.resolve('@modelcontextprotocol/client');}catch(e){if(e.code==='ERR_MODULE_NOT_FOUND'){emit({status:'skipped',reason:'Official SDK v2 client not installed in the reviewed local project',gatewayVersion:VERSION});return;}throw e;}
  const {Client}=await import('@modelcontextprotocol/client');
  const {StdioClientTransport}=await import('@modelcontextprotocol/client/stdio');
  const dir=await fs.mkdtemp(path.join(os.tmpdir(),'origen-sdk-probe-'));
  let client,transport;
  try{
    const config=path.join(dir,'config.json');await fs.writeFile(config,JSON.stringify({servers:[]}),{flag:'wx',mode:0o600});
    client=new Client({name:'origen-independent-sdk-probe',version:VERSION},{versionNegotiation:{mode:'legacy'}});
    transport=new StdioClientTransport({command:process.execPath,args:[fileURLToPath(new URL('../src/cli.mjs',import.meta.url)),'serve','--config',config,'--no-dashboard']});
    await client.connect(transport);
    const info=client.getServerVersion(),list=await client.listTools();
    if(info?.version!==VERSION||!list.tools.some(t=>t.name==='origen_ping'))throw Error('Unexpected SDK handshake or tool catalog');
    const result=await client.callTool({name:'origen_ping',arguments:{}});
    if(result.isError||JSON.parse(result.content[0].text).status!=='connected')throw Error('Independent SDK ping failed');
    emit({status:'passed',passed:true,transport:'stdio',protocolEra:'legacy',gatewayVersion:VERSION,toolCount:list.tools.length,modernProtocolVerified:false});
  }finally{try{if(client)await client.close();else if(transport)await transport.close();}finally{await fs.rm(dir,{recursive:true,force:true});}}
}
try{await main();}catch(e){emit({status:'failed',passed:false,reason:e.message});process.exitCode=1;}
