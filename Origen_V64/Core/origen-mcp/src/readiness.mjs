import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {VERSION,validateConfig} from './config.mjs';
import {diagnostics,readRegular} from './admin.mjs';
import {createHash} from 'node:crypto';
const result=(id,level,message)=>({id,level,message});
export async function inspectReadiness(c,{configFile,platform=process.platform,nodeVersion=process.versions.node}={}){
 validateConfig(c);const checks=[];const add=(id,level,msg)=>checks.push(result(id,level,msg));
 add('node',Number(nodeVersion.split('.')[0])>=22?'pass':'block','Node.js 22 or newer required');
 add('platform',['win32','linux','darwin'].includes(platform)?'pass':'warn','Desktop platform support; actual host tests separate');
 if(configFile){try{const st=await fs.lstat(configFile);if(!st.isFile()||st.isSymbolicLink())add('config-file','block','Configuration must be a regular non-symlink file');else{add('config-file','pass','Configuration exists');if(platform!=='win32')add('config-mode',st.mode&0o077?'warn':'pass','Configuration owner-only permission check');if(st.nlink>1)add('config-links','warn','Configuration has multiple hard links');}}catch(e){add('config-file',e.code==='ENOENT'?'warn':'block',e.code==='ENOENT'?'Configuration not initialized':'Configuration unavailable');}}
 if(!c.servers.length)add('inventory','warn','No upstream servers configured');
 const ds=await diagnostics(c);const servers=c.servers.map((s,i)=>{const d=ds[i],items=[];const check=(id,level,message)=>items.push(result(id,level,message));
 check('enabled',s.enabled?'pass':'info',s.enabled?'Enabled':'Disabled; no launch');
 if(s.transport==='stdio'){check('executable',d.executableExists?'pass':'block','Executable exists and is accessible');if(s.cwd)check('cwd',d.cwdExists?'pass':'block','Working directory availability');if(s.artifact||s.bundle)check('integrity',d.artifactValid?'pass':'block','Staged source integrity');else check('integrity','warn','No pinned staged source');for(const k of s.envAllow??[])if(!Object.hasOwn(process.env,k))check('environment','warn','Missing configured environment variable');}
 else {check('transport','pass','Validated HTTP URL; no network request made');if(s.tokenEnv)check('credential',process.env[s.tokenEnv]?'pass':'block','Credential environment variable availability');if(s.tokenVault)check('vault',d.warnings.some(w=>/Vault|passphrase/.test(w))?'block':'info','Vault presence only; decryption not tested');}
 if(s.isolation)check('isolation',d.warnings.some(w=>w.includes('isolation unavailable'))?'block':'info','Isolation dependency check only; containment not tested');
 const approved=Object.entries(s.tools).filter(([,v])=>v!=='deny');check('policy',approved.length?'pass':'warn',approved.length?'Configured tool policies exist':'No approved tools');if(approved.some(([k])=>!s.pins?.[k]))check('fingerprints','warn','Some policies lack fingerprints');
 return {id:s.id,enabled:s.enabled,transport:s.transport,checks:items,readyToProbe:!items.some(x=>x.level==='block')};});
 return {version:VERSION,platform,checks,servers,readyToProbe:!checks.some(x=>x.level==='block')&&servers.filter(s=>s.enabled).every(s=>s.readyToProbe),verifiedConnection:false,launchedProcesses:false,networkRequests:false};
}
export async function configFingerprint(file){const bytes=await readRegular(file);validateConfig(JSON.parse(bytes.toString('utf8')));return {sha256:createHash('sha256').update(bytes).digest('hex'),bytes:bytes.length};}
export function clientReadiness(){return {platform:process.platform,runtime:process.version,entrypoint:fileURLToPath(new URL('./cli.mjs',import.meta.url)),clients:[{id:'codex',transport:'stdio',configuration:'export available',verified:false},{id:'claude',transport:'stdio',configuration:'export available',verified:false},{id:'cursor',transport:'stdio',configuration:'export available',verified:false},{id:'vscode',transport:'stdio',configuration:'export available',verified:false},{id:'chatgpt-desktop',transport:'stdio',configuration:'local plugin package',verified:false}],note:'No host access, entitlement, or connection verified by this report.'};}
