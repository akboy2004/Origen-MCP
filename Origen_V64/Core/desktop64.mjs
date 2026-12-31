// The public surface contains no operator controls, paths, raw commands or render launcher.
import {Studio,studioTools} from './studio61.mjs';
import {fileURLToPath} from 'node:url';
import {verifyPrivateWindowsFolder} from './desktop-privacy.mjs';
import path from 'node:path';
import {setTimeout as sleep} from 'node:timers/promises';
import {Projects,projectTools} from './continuity63.mjs';
const dir=fileURLToPath(new URL('../Queue/',import.meta.url));
await verifyPrivateWindowsFolder(dir);
const queue=new Studio(path.resolve(dir));
const projects=new Projects(queue);
process.stdin.once('end',()=>{try{projects.disconnect();}catch{/* lease expires independently */}});
const service={
 tools:[...studioTools,...projectTools],
 async call(name,args,signal){
  try{
   if(signal?.aborted)throw Error();
   if(name.startsWith('origen_project_')){
    let info=projects.call(name,args);
    if(name==='origen_project_read'&&args.waitSeconds){
     const until=Date.now()+args.waitSeconds*1000;
     while(info.state==='pending'&&Date.now()<until){
      await sleep(350,undefined,{signal});info=projects.call(name,args);
     }
    }
    return {content:[{type:'text',text:JSON.stringify(info)}],structuredContent:info};
   }
   const {info,png}=queue.call(name,args);
   if(name==='origen_connection_health')info.projectTools=projectTools.length;
   const content=[{type:'text',text:JSON.stringify(info)}];
   if(png)content.push({type:'image',mimeType:'image/png',data:png.toString('base64')});
   return {content,structuredContent:info};
  }catch{return {isError:true,content:[{type:'text',text:name.startsWith('origen_project_')?'Verify the project slug, open code, private notes, revision, approval and lease. Read again before saving.':'Check plan against origen_studio_capabilities, pairing, ticket, expiry and local approval. No automatic retry.'}]};}
 }
};
const {start}=await import('./local-v55.mjs');
start(service);
