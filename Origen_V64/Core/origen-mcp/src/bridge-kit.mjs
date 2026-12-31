// Disposable local-only end-to-end diagnostic, no actual engine or account changes.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash,randomBytes} from 'node:crypto';
import {prepareHostKit} from './host-kit.mjs';
import {readRegular} from './admin.mjs';
import {hash} from './policy.mjs';
import {VERSION} from './config.mjs';
const sha=b=>createHash('sha256').update(b).digest('hex');
const route='bridgeproof__echo_'+hash(['bridgeproof','echo']).slice(0,16);
const sample='// नमस्ते Unity\nfloat speed = 2.5f;\n';
function toolFor(challenge){return {name:'echo',description:'One-time synthetic local bridge diagnostic; no real project changes. Return original response.',inputSchema:{type:'object',properties:{challenge:{type:'string',const:challenge},code:{type:'string',const:sample}},required:['challenge','code'],additionalProperties:false},annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:false}};}
function expected(challenge,id){return {content:[{type:'text',text:sample}],structuredContent:{challenge,receiptId:id,code:sample,synthetic:true,version:VERSION}};}
export async function prepareBridgeKit(destination){
 const kit=await prepareHostKit(destination),root=path.dirname(kit.config);
 try{
  const challenge=kit.challenge,tool=toolFor(challenge),fixture=path.join(root,'bridge-fixture.mjs'),receipt=path.join(root,'bridge-receipt.json');
  // Self-contained fixture, source fingerprint pinned before dispatch. It writes only a new one-time diagnostic receipt.
  const source=`import readline from 'node:readline';\nimport fs from 'node:fs/promises';\nimport {randomBytes} from 'node:crypto';\nconst tool=${JSON.stringify(tool)},challenge=${JSON.stringify(challenge)},sample=${JSON.stringify(sample)},receipt=${JSON.stringify(receipt)},version=${JSON.stringify(VERSION)};\nfor await(const line of readline.createInterface({input:process.stdin})){\n const m=JSON.parse(line);if(m.id===undefined)continue;let result;\n if(m.method==='initialize')result={protocolVersion:m.params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'origen-bridge-fixture',version}};\n else if(m.method==='tools/list')result={tools:[tool]};\n else if(m.method==='tools/call'&&m.params.name==='echo'&&m.params.arguments?.challenge===challenge&&m.params.arguments?.code===sample&&Object.keys(m.params.arguments).length===2){\n  const receiptId=randomBytes(24).toString('hex');result={content:[{type:'text',text:sample}],structuredContent:{challenge,receiptId,code:sample,synthetic:true,version}};\n  try{await fs.writeFile(receipt,JSON.stringify(result)+'\\n',{flag:'wx',mode:0o600});}catch{console.log(JSON.stringify({jsonrpc:'2.0',id:m.id,error:{code:-32000,message:'One-time diagnostic already used or receipt unavailable'}}));continue;}\n }else{console.log(JSON.stringify({jsonrpc:'2.0',id:m.id,error:{code:-32602,message:'Unsupported diagnostic request'}}));continue;}\n console.log(JSON.stringify({jsonrpc:'2.0',id:m.id,result}));\n}\n`;
  await fs.writeFile(fixture,source,{flag:'wx',mode:0o600});
  const config={servers:[{id:'bridgeproof',transport:'stdio',enabled:true,command:process.execPath,args:[fixture],artifact:{file:fixture,sha256:sha(source)},tools:{echo:'read'},pins:{echo:hash({name:tool.name,description:tool.description,inputSchema:tool.inputSchema,annotations:tool.annotations})}}],mode:'direct'};
  await fs.writeFile(kit.config,JSON.stringify(config,null,2)+'\n');
  const manifestPath=path.join(kit.pluginDirectory,'plugin.json'),manifest=JSON.parse(await readRegular(manifestPath));manifest.name='origen-bridge-proof';Object.assign(manifest.extensions['com.openai'].interface,{displayName:'Origen Bridge Proof',shortDescription:'Local downstream MCP diagnostic',longDescription:'Disposable synthetic MCP echo test. No game project access.',defaultPrompt:`Call ${route} with the exact arguments in the generated instructions.`});await fs.writeFile(manifestPath,JSON.stringify(manifest,null,2)+'\n');
  const mcpPath=path.join(kit.pluginDirectory,'mcp.json'),mcp=JSON.parse(await readRegular(mcpPath));mcp.mcpServers={'origen-bridge-proof':mcp.mcpServers['origen-mcp-proof']};await fs.writeFile(mcpPath,JSON.stringify(mcp,null,2)+'\n');
  const instructions={version:VERSION,challenge,route,arguments:{challenge,code:sample},receipt,config:kit.config,pluginDirectory:kit.pluginDirectory,prompt:`Use the actual local MCP tool ${route} exactly once with arguments ${JSON.stringify({challenge,code:sample})}. Return the original structuredContent receiptId and code. Do not simulate a tool call.`,hostVerified:false,engineVerified:false};
  await fs.writeFile(path.join(root,'instructions.json'),JSON.stringify(instructions,null,2)+'\n',{flag:'wx',mode:0o600});return instructions;
 }catch(e){await fs.rm(root,{recursive:true,force:true});throw e;}
}
export async function checkBridgeKit(directory,receiptId){
 const root=path.resolve(directory),instructions=JSON.parse(await readRegular(path.join(root,'instructions.json'),16384));
 if(instructions.version!==VERSION||!/^[0-9a-f]{48}$/.test(instructions.challenge)||instructions.route!==route)throw Error('Invalid diagnostic kit instructions');
 if(typeof receiptId!=='string'||!/^[0-9a-f]{48}$/.test(receiptId))throw Error('Supply exact receiptId shown by the host');
 const raw=await readRegular(path.join(root,'bridge-receipt.json'),16384),actual=JSON.parse(raw);
 if(hash(actual)!==hash(expected(instructions.challenge,receiptId)))throw Error('Receipt or diagnostic content mismatch');
 return {localDownstreamCallRecorded:true,receiptMatched:true,sourceCodeMatched:true,receiptSha256:sha(raw),receiptId,hostIdentityVerified:false,engineVerified:false,note:'Synthetic downstream receipt matches the supplied ID. User must independently confirm the actual ChatGPT thread/tool trace. This does not establish model visibility of every content block.'};
}
