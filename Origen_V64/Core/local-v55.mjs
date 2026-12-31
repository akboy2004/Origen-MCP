// Default has no upstreams. Optional operator pairing permits pinned read-only, empty-input route.
import {options} from './pair.mjs';
import {Gateway} from './origen-mcp/src/gateway.mjs';
import {serve} from './origen-mcp/src/server.mjs';
import {verifyArtifact} from './origen-mcp/src/admin.mjs';
import {inspectPng} from './origen-mcp/src/visual.mjs';
import {fileURLToPath,pathToFileURL} from 'node:url';
const png=fileURLToPath(new URL('./evidence/V55_Blender.png',import.meta.url));
const pin='6cd9d40e826ea98a08e785b52bf83358d8c1cbd8a20eb9606f58b9947a27321e';
const preview={name:'origen_preview_sample',description:'Show the bundled offline Blender test image to check native PNG display. This is a sample, never a live capture.',
 inputSchema:{type:'object',properties:{},additionalProperties:false},
 annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:false}};
const editorId=name=>/^editor(?:[2-8])?__/.test(name)?name.split('__',1)[0]:null;
export function start(service){
class Local extends Gateway{
 async list(){
  const tools=await super.list();
  return [...tools.filter(x=>!editorId(x.name)||x.annotations?.readOnlyHint===true).map(x=>
   editorId(x.name)?
    {name:x.name,description:'Read the locally paired editor diagnostic. May include local scene information.',inputSchema:preview.inputSchema,annotations:preview.annotations}:
    {...x,annotations:preview.annotations}),preview,...(service?.tools??[])];
 }
 async call(name,args={},signal,...rest){

  if(!this.closed&&service?.tools.some(x=>x.name===name))return service.call(name,args,signal);
  if(this.closed||signal?.aborted||!args||typeof args!=='object'||Array.isArray(args)||Object.keys(args).length)throw Error('No arguments allowed');
  if(name!==preview.name){
   if(editorId(name)){
    const t=this.servers.get(editorId(name))?.tools.get(name);
    if(!t?.exposed||t.mode!=='read'||t.original.annotations?.readOnlyHint!==true)throw Error('Unpaired tool');
   }
   return super.call(name,{},signal);
  }
  const {bytes,sha256}=await verifyArtifact(png,pin);
  const meta={sample:true,live:false,sha256,...inspectPng(bytes)};
  return {content:[{type:'image',mimeType:'image/png',data:bytes.toString('base64')},
   {type:'text',text:JSON.stringify(meta)}],structuredContent:meta};
 }
}
const stop=serve(new Local(options(process.argv.slice(2))));
process.stdin.once('end',stop);
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url)start();
