import {createInterface} from 'node:readline/promises';
import {once} from 'node:events';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
import {supportedNode} from './Core/connect.mjs';

async function run(){
 if(!supportedNode(process.versions.node))throw Error('Install Node.js 24 LTS using SETUP.cmd.');
 if(!process.stdin.isTTY)throw Error('Use a local terminal.');
 let mode=process.argv[2]||'start';
 if(process.argv.length>3||!['start','mcp','servers','upgrade','claude','chat','ai','studio','cloudflare','setup-cloud','enroll','export','connect'].includes(mode))throw Error('Use ORIGEN.cmd to choose a mode.');
 const {locations,inspectInstall,stageInstall,main}=await import('./Core/install61.mjs');
 if(mode==='start'){
  const menu=createInterface({input:process.stdin,output:process.stdout,historySize:0});
  try{
   console.log('Origen MCP   /   V64\n\n1. Web chat (manual, no API key)\n2. Claude Desktop (local MCP)\n3. Studio for another MCP client\n4. Configured Cloudflare owner service\n5. Direct cloud API (requires a key, charges may apply)\n6. MCP connections in this terminal');
   mode=({1:'chat',2:'claude',3:'studio',4:'cloudflare',5:'ai',6:'mcp'})[(await menu.question('Mode or Enter to exit > ')).trim()];
  }finally{menu.close();}
  if(!mode)return;
 }
 if(mode==='servers'||mode==='mcp')return main('mcp');
 if(mode==='connect'||mode==='export')return main(mode==='connect'?'hub':'export');
 const {startPanel}=await import('./Core/panel61.mjs');
 const {Studio}=await import('./Core/studio61.mjs');
 const {ChatAccess}=await import('./Core/chat64.mjs');
 const {singleStudio,registerClaude,desktopFolder}=await import('./clients.mjs');
 const site=locations();
 if(mode==='upgrade'){console.log(await (await import('./Core/install61.mjs')).upgradeGithub(site));return;}
 await stageInstall(site);
 await inspectInstall(site);
 const ui=createInterface({input:process.stdin,output:process.stdout});
 const ask=async text=>(await ui.question(text)).trim();
 let q,studio,stop,web,cloud;
 try{
  if(mode==='enroll')return await (await import('./cloud.mjs')).enroll(site,ask);
  if(mode==='setup-cloud')return await (await import('./cloud.mjs')).setup(site,ask);
  let model=null;
  if(mode==='ai'){
   console.log('Optional cloud API. Each send uses your API quota and may incur charges. No automatic retries.');
   const name=process.env.ORIGEN_CHAT_MODEL||await ask('Enter only your API model ID (gemini-..., gpt-... or claude-...), or Enter to cancel > ');
   if(!name)return;
   model=(await import('./model.mjs')).cloudModel(name);
   console.log('Cloud API: '+model.label+'. Check pricing and data policies before sending.');
  }
  q=new Studio(site.queue);
  const chat=new ChatAccess(q);
  const restore=mode==='cloudflare'&&chat.saved()?.mode==='https';
  studio=await startPanel(q,restore);
  stop=singleStudio(q);
  if(mode==='claude'){
   const status=await registerClaude(desktopFolder(),site.target,ask);
   if(status==='cancelled')return;
   console.log(status==='added'?'Origen registered. Restart Claude Desktop now.':'Claude configuration already matches.');
  }
  if(mode==='cloudflare'){
   cloud=await (await import('./cloud.mjs')).start(site,ask);
   if(!cloud)return;
   console.log(restore?'Approved HTTPS mode restored.':'First use: in Studio choose Direct - Owner HTTPS + OAuth and Connect.');
   console.log('ChatGPT custom MCP URL (OAuth required): '+cloud.endpoint);
  }
  console.log('Open the private link on this PC only. Keep it out of chat and screenshots.');
  if(mode==='chat'||mode==='ai'){
   web=await (await import('./chat.mjs')).chatPage(site,studio.url,model);
   if(!model)studio.setHelper(web.url);
   console.log('Web chat helper: '+web.url);
   console.log(model?'Review each prompt in the helper. Only Send contacts the provider. Approve actions in Studio.':'No API, login or tunnel. Review and copy the prompt, then paste one JSON reply. Open Studio for approval.');
  }else{
   console.log('Private Studio: '+(mode==='cloudflare'?studio.url.replace('/#','/?chat#'):studio.url));
   console.log('In your chat, use origen_github_connect for a public GitHub MCP link. For a task, use origen_find_tools to find the relevant tool, then request one action. Wait for my local review.');
  }
  const prompt=ui.question('Press Enter to close. An action already sent may still finish. ');
  await Promise.race([prompt,once(ui,'close'),...(cloud?[cloud.ended]:[])]);
 }finally{
  ui.close();web?.close();
  try{await cloud?.close();}finally{
   try{await studio?.close();}finally{try{stop?.();}finally{q?.close();}}
  }
 }
}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)
 run().catch(e=>{
  console.error('Origen stopped. '+(e instanceof SyntaxError?'Check the file format. Existing settings were retained.':e.code?'Check local paths, supported Node version, file permissions and existing Studio sessions.':e.message));
  process.exitCode=2;
 });
