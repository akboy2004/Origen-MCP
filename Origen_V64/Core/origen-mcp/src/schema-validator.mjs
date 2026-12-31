// Optional standard-library backend; explicitly locally reviewed, bounded worker, no remote refs.
import path from 'node:path';
import {execFile} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {executableDigest} from './execution.mjs';
import {checkArguments,hash} from './policy.mjs';
import {resourceAdmission} from './resource-budget.mjs';
const script=fileURLToPath(new URL('../scripts/schema-validator.py',import.meta.url));
const versionPattern=/^4\.[0-9]+\.[0-9]+$/;
export function validateSchemaProfile(p){if(p===undefined)return;if(!p||typeof p!=='object'||Array.isArray(p)||Object.keys(p).some(k=>!['python','sha256','version'].includes(k))||typeof p.python!=='string'||!path.isAbsolute(p.python)||p.python.includes('\0')||!(/^[0-9a-f]{64}$/).test(p.sha256)||typeof p.version!=='string'||!versionPattern.test(p.version))throw Error('Invalid reviewed Python schema validator profile');}
export class SchemaValidator{
 constructor(profile,budget){validateSchemaProfile(profile);this.profile=profile;this.budget=budget;this.cache=new Map();this.active=0;}
 async run(op,schema,value,signal){
  if(this.active>=4)throw Error('Schema validator busy; no upstream dispatch');
  this.active++;
  try{
   resourceAdmission(this.budget);if(signal?.aborted)throw Error('Schema validation cancelled');
   if(await executableDigest(this.profile.python)!==this.profile.sha256)throw Error('Schema validator executable changed');
   if(signal?.aborted)throw Error('Schema validation cancelled');
   if(schema!==undefined)checkArguments(schema);if(value!==undefined)checkArguments(value);
   const data=Buffer.from(JSON.stringify({op,version:this.profile.version,...(schema!==undefined?{schema}:{}),...(value!==undefined?{value}:{})}));
   if(data.length>524288)throw Error('Schema validator input exceeds limit');
   const env=Object.fromEntries(Object.entries(process.env).filter(([k])=>/^(systemroot|windir)$/i.test(k)));
   await new Promise((resolve,reject)=>{const child=execFile(this.profile.python,['-I',script],{env,windowsHide:true,timeout:5000,killSignal:'SIGKILL',maxBuffer:8192,signal},(error,stdout)=>{if(error||stdout.trim()!=='{"ok":true}')reject(Error('Reviewed JSON Schema validator rejected input or was unavailable'));else resolve();});child.stdin.on('error',()=>{});child.stdin.end(data);});
  }finally{this.active--;}
 }
 async check(schema,signal){const k=hash(schema);if(this.cache.has(k))return;await this.run('schema',schema,undefined,signal);this.cache.set(k,true);if(this.cache.size>256)this.cache.delete(this.cache.keys().next().value);}
 async validate(schema,value,signal){await this.run('instance',schema,value,signal);}
}
export async function makeSchemaProfile(python,version){const p={python,version,sha256:await executableDigest(python)};validateSchemaProfile(p);await new SchemaValidator(p).run('probe');return p;}
