// Open the local paste or previously approved HTTPS workflow. Never load the tunnel launcher or a remote profile.
import {createInterface} from 'node:readline/promises';
import {supportedNode} from './Core/connect.mjs';

async function launch(){
 const fixed=process.argv[2]==='fixed';
 if(process.argv.length!==(fixed?3:2))throw Error('Use FREE.cmd or FIXED.cmd.');
 if(!supportedNode(process.versions.node))throw Error('Use Node.js 24 LTS.');
 if(!process.stdin.isTTY)throw Error('Use a local terminal.');
 const {locations,stageInstall,inspectInstall}=await import('./Core/install61.mjs');
 const {Studio}=await import('./Core/studio61.mjs');
 const {ChatAccess}=await import('./Core/chat64.mjs');
 const {startPanel}=await import('./Core/panel61.mjs');
 const site=locations();
 await stageInstall(site);
 await inspectInstall(site);
 const q=new Studio(site.queue);
 const ui=createInterface({input:process.stdin,output:process.stdout});
 let panel;
 try{
  if(q.control())throw Error('Studio is paused. Review the pause in OPTIONS.cmd before continuing.');
  const chat=new ChatAccess(q);
  const prior=chat.saved();
  // Do not replace an existing direct preference without asking the operator.
  if(!fixed && prior && prior.mode!=='paste'){
   console.log('A direct connection is saved. Switching to manual paste changes your Studio preference.');
   console.log('Your connected MCP servers stay in place. Stop any separate tunnel yourself.');
   if((await ui.question('Type SWITCH for manual mode or Enter to keep your settings > ')).trim()!=='SWITCH')return;
  }
  if(fixed){
   const resume=prior?.mode==='https';
   panel=await startPanel(q,resume);
   console.log('Origen V64 | Owner HTTPS | Studio only');
   console.log(resume?'Restored approved HTTPS mode.':'First use: select Direct - Owner HTTPS + OAuth and click Connect in Studio.');
   console.log('The OAuth server and ngrok must run separately. No tunnel or external service was started.');
   console.log('Private Studio URL for this PC only. Never send this link to chat.');
   console.log(panel.url.replace('/#','/?chat#'));
   await ui.question('Press Enter to close Studio. An action already sent may finish. ');
   return;
  }
  panel=await startPanel(q,false);
  chat.change({mode:'paste',remember:true});
  console.log('Origen V64 | ChatGPT Free | Manual copy and paste');
  console.log('No tunnel started. No OpenAI API key or Codex needed. Use a separate normal chat.');
  console.log('Keep the private Studio URL on this PC. Do not send it to anyone or paste it into chat.');
  console.log(panel.url.replace('/#','/?chat#'));
  console.log('1. Check the prompt for private details. Copy prompt, paste into ChatGPT and add your task.');
  console.log('2. Paste the JSON reply in Studio. Check plan > Send for local review.');
  console.log('3. Verify the exact action and approve locally. Share only reviewed results.');
  await ui.question('Press Enter to close Studio. An action already sent may finish. ');
 }finally{
  ui.close();
  try{await panel?.close();}finally{q.close();}
 }
}
launch().catch(err=>{
 console.error('Free mode stopped. '+(err.code?'Check local permissions and the complete V64 extraction.':err.message));
 process.exitCode=2;
});
