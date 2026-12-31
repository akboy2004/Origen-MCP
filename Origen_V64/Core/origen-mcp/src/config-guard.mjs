import {createHash} from 'node:crypto';
import {readRegular} from './admin.mjs';
import {validateConfig} from './config.mjs';
const digest=b=>createHash('sha256').update(b).digest('hex');
// Bind a live gateway to the exact reviewed on-disk configuration. Changes require a new session.
// A local administrator can always change files or processes; this is not an OS sandbox.
export async function guardedConfig(file){
 let bytes,missing=false;try{bytes=await readRegular(file);}catch(e){if(e.code!=='ENOENT')throw e;missing=true;}
 const config=missing?{servers:[],dashboard:{port:0}}:validateConfig(JSON.parse(bytes.toString('utf8')));const original=missing?null:digest(bytes);
 return {config,guard:async()=>{try{const b=await readRegular(file);return original!==null&&digest(b)===original;}catch(e){return original===null&&e.code==='ENOENT';}}};
}
