// Explicit local diagnostic package. No host settings, account installation or network access.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {VERSION} from './config.mjs';
import {readRegular} from './admin.mjs';
import {initHostProof} from './host-proof.mjs';
const source=fileURLToPath(new URL('./',import.meta.url));
export async function prepareHostKit(destination){
 if(typeof destination!=='string'||!destination||destination.includes('\0'))throw Error('Supply a new local host kit directory');
 const root=path.resolve(destination),rel=path.relative(source,root);
 if(!rel||(!path.isAbsolute(rel)&&rel!=='..'&&!rel.startsWith('..'+path.sep)))throw Error('Host kit must be outside the runtime source directory');
 await fs.mkdir(root,{mode:0o700}); // refuse preexisting destinations; never overwrite user settings
 const config=path.join(root,'proof-config.json'),plugin=path.join(root,'origen-mcp-proof');
 try{
  const proof=await initHostProof(config);
  await fs.mkdir(plugin,{mode:0o700});const dst=path.join(plugin,'src');await fs.mkdir(dst,{mode:0o700});
  for(const name of await fs.readdir(source)){
   if(!/^[a-z0-9-]+\.(mjs|js|css|html)$/.test(name))throw Error('Unexpected runtime source entry');
   await fs.writeFile(path.join(dst,name),await readRegular(path.join(source,name)),{flag:'wx',mode:0o600});
  }
  const manifest={$schema:'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json',name:'origen-mcp-proof',version:VERSION,description:'Isolated local MCP invocation diagnostic. No upstream servers.',author:{name:'OrigenTechnologies'},extensions:{'com.openai':{interface:{displayName:'Origen MCP Proof',shortDescription:'Local connection diagnostic',longDescription:'Verify a harmless local MCP call with a one-time receipt. Requires a compatible local desktop plugin host.',developerName:'OrigenTechnologies',category:'Productivity',defaultPrompt:'Call origen_host_proof and return its exact receiptId.'}}}};
  const mcp={$schema:'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json',mcpServers:{'origen-mcp-proof':{type:'stdio',command:process.execPath,args:['${PLUGIN_ROOT}/src/cli.mjs','serve','--no-dashboard','--config',config],cwd:'${PLUGIN_ROOT}'}}};
  await fs.writeFile(path.join(plugin,'plugin.json'),JSON.stringify(manifest,null,2)+'\n',{flag:'wx',mode:0o600});
  await fs.writeFile(path.join(plugin,'mcp.json'),JSON.stringify(mcp,null,2)+'\n',{flag:'wx',mode:0o600});
  return {version:VERSION,pluginDirectory:plugin,config,receipt:proof.receipt,challenge:proof.challenge,existingConfigModified:false,hostInstalled:false,hostVerified:false,prompt:'Call origen_host_proof using the actual local MCP tool. Return the exact receiptId. Do not simulate.',verifyArguments:[process.execPath,path.join(source,'cli.mjs'),'host-proof-check','REPLACE_WITH_RECEIPT_ID','--config',config]};
 }catch(e){await fs.rm(root,{recursive:true,force:true});throw e;}
}
