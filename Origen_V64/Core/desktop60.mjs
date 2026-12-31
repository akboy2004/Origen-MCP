// The public surface contains no operator controls, paths, raw commands or render launcher.
import {Queue,desktopTools} from './queue56.mjs';
import {fileURLToPath} from 'node:url';
import {verifyPrivateWindowsFolder} from './desktop-privacy.mjs';
import path from 'node:path';
const dir=fileURLToPath(new URL('../Queue/',import.meta.url));
await verifyPrivateWindowsFolder(dir);
const queue=new Queue(path.resolve(dir));
const service={
 tools:desktopTools,
 call(name,args,signal){
  try{
   if(signal?.aborted)throw Error();
   const {info,png}=queue.call(name,args);
   const content=[{type:'text',text:JSON.stringify(info)}];
   if(png)content.push({type:'image',mimeType:'image/png',data:png.toString('base64')});
   return {content,structuredContent:info};
  }catch{return {isError:true,content:[{type:'text',text:'Check plan, private ticket, expiry, local pause or approval. No automatic retry.'}]};}
 }
};
const {start}=await import('./local-v55.mjs');
start(service);
