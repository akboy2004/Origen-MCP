import {plain,safeName,validateConfig} from './config.mjs';
import {importClientServer,editConfig} from './manage.mjs';
import {readRegular} from './admin.mjs';
import {createHash} from 'node:crypto';
const sha=s=>createHash('sha256').update(s).digest('hex');
export function planImport(c,doc,{prefix='',selected}={}){
 validateConfig(c);if(!plain(doc)||!plain(doc.mcpServers??doc.servers)||doc.mcpServers&&doc.servers)throw Error('Expected exactly one client server map');const source=doc.mcpServers??doc.servers;
 const keys=Object.keys(source);if(keys.length>250)throw Error('Client inventory limit');if(prefix!==''&&!safeName(prefix))throw Error('Invalid ID prefix');if(selected!==undefined&&(!Array.isArray(selected)||selected.length>50||new Set(selected).size!==selected.length||selected.some(k=>!Object.hasOwn(source,k))))throw Error('Invalid selection');
 const draft=structuredClone(c),entries=[];for(const key of selected??keys){const id=prefix?`${prefix}-${key}`:key;let reason='';if(!safeName(id))reason='Invalid server ID';else if(draft.servers.some(s=>s.id===id))reason='ID already exists';else if(draft.servers.length>=50)reason='Gateway capacity reached';else if(!plain(source[key]))reason='Invalid server object';else if(Object.keys(source[key]).some(k=>!['type','command','args','cwd','url','env','headers'].includes(k)))reason='Unsupported configuration fields; manual review required';else if(source[key].command&&source[key].url)reason='Ambiguous transport';
 if(!reason){const next=structuredClone(draft);try{importClientServer(next,doc,key,id);validateConfig(next);draft.servers=next.servers;entries.push({id,key,status:'ready',transport:draft.servers.at(-1).transport,enabled:false});continue;}catch{reason='Unsupported transport, credentials, or invalid launch settings';}}
 entries.push({id,key,status:'skipped',reason});}
 const added=draft.servers.slice(c.servers.length);return {entries,ready:added.length,skipped:entries.length-added.length,added};
}
export async function readImportSource(file){const bytes=await readRegular(file);return {doc:JSON.parse(bytes.toString('utf8')),sha256:sha(bytes)};}
export async function previewImport(c,file,options){const {doc,sha256}=await readImportSource(file);const {added,...plan}=planImport(c,doc,options);return {...plan,sha256,reviewDigest:sha(JSON.stringify([sha256,c,options??{}])),applied:false};}
export async function applyImport(file,source,expected,options){const {doc,sha256}=await readImportSource(source);let result;await editConfig(file,c=>{if(sha(JSON.stringify([sha256,c,options??{}]))!==expected)throw Error('Import source, selection or target configuration changed; preview again');const {added,...plan}=planImport(c,doc,options);if(!added.length)throw Error('No valid new servers to import');c.servers.push(...added);result={...plan,sha256,applied:true};});return result;}
