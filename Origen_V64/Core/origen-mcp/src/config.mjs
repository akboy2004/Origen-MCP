import {validateWindowsJob} from './windows-job.mjs';
import {validateProcessLimits} from './process-limits.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {validateExecution} from './execution.mjs';
import {validateResourceBudget} from './resource-budget.mjs';
import {validateSchemaProfile} from './schema-validator.mjs';
export const VERSION='0.34.0';
export const defaultPath=()=>process.env.ORIGEN_CONFIG || path.join(os.homedir(),'.origen-mcp','config.json');
const own=(o,k)=>Object.hasOwn(o,k);
export const plain=o=>o!==null && typeof o==='object' && !Array.isArray(o);
export const safeName=s=>typeof s==='string' && /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$/.test(s) && !['constructor','prototype','__proto__'].includes(s);
export function validateConfig(c){
 if(!plain(c)||!Array.isArray(c.servers)||c.servers.length>50)throw Error('Expected config with up to 50 servers');
 validateResourceBudget(c.resourceBudget);validateSchemaProfile(c.schemaValidator);
 const seen=new Set();
 for(const s of c.servers){
  if(!plain(s)||!safeName(s.id)||seen.has(s.id))throw Error('Invalid or duplicate server id'); seen.add(s.id);
  if(typeof s.enabled!=='boolean')throw Error(`${s.id}: enabled must be boolean`);
  if(!['stdio','http'].includes(s.transport))throw Error(`${s.id}: unsupported transport`);
  if(s.transport==='stdio'){
   if(typeof s.command!=='string'||!path.isAbsolute(s.command)||!Array.isArray(s.args)||s.args.some(a=>typeof a!=='string'))throw Error(`${s.id}: absolute executable and string args required`);
   if(process.platform==='win32'&&/\.(cmd|bat|ps1)$/i.test(s.command))throw Error(`${s.id}: use executable directly, not shell scripts`);
   if(s.args.length>128||s.args.some(a=>a.length>8192||a.includes('\0'))||s.command.includes('\0'))throw Error('Invalid launch arguments');
   if(s.cwd!==undefined&&(typeof s.cwd!=='string'||!path.isAbsolute(s.cwd)||s.cwd.includes('\0')))throw Error(`${s.id}: cwd must be absolute`);
   if(s.envAllow!==undefined&&(!Array.isArray(s.envAllow)||s.envAllow.some(x=>typeof x!=='string'||!/^\w+$/.test(x))))throw Error('Invalid envAllow');
  } else {
   const u=new URL(s.url); if(u.username||u.password||u.hash||!['https:','http:'].includes(u.protocol)||u.protocol==='http:'&&!['127.0.0.1','[::1]','localhost'].includes(u.hostname))throw Error('HTTP requires loopback; remote requires HTTPS without embedded credentials');
   if(s.tokenEnv!==undefined&&(typeof s.tokenEnv!=='string'||!/^\w+$/.test(s.tokenEnv)||['ORIGEN_VAULT_PASSPHRASE','ORIGEN_HTTP_TOKEN'].includes(s.tokenEnv.toUpperCase())))throw Error('Invalid tokenEnv');
   if(s.tokenVault!==undefined&&(s.tokenEnv!==undefined||typeof s.tokenVault!=='string'||!path.isAbsolute(s.tokenVault)||s.tokenVault.includes('\0')))throw Error('Invalid or conflicting token vault');
  }
  if(s.apiKeyEnv!==undefined&&(s.transport!=='http'||typeof s.apiKeyEnv!=='string'||!/^\w+$/.test(s.apiKeyEnv)||['ORIGEN_VAULT_PASSPHRASE','ORIGEN_HTTP_TOKEN'].includes(s.apiKeyEnv.toUpperCase())))throw Error('Invalid X-API-Key environment reference');
  if(s.oauthAutoRefresh!==undefined){const a=s.oauthAutoRefresh;if(s.transport!=='http'||!s.tokenVault||s.tokenEnv||!plain(a)||Object.keys(a).some(k=>!['profile','leewaySeconds'].includes(k))||!plain(a.profile)||!Number.isSafeInteger(a.leewaySeconds)||a.leewaySeconds<0||a.leewaySeconds>300)throw Error('Invalid reviewed automatic OAuth refresh setting');}
  if(s.vaultProvider!==undefined&&(s.transport!=='http'||!s.tokenVault||!['passphrase','dpapi'].includes(s.vaultProvider)))throw Error('Invalid vault provider');
  if(s.transport==='stdio'&&s.tokenVault!==undefined)throw Error('Token vault is HTTP-only');
  if(s.isolation!==undefined&&(s.isolation!=='bubblewrap'||s.transport!=='stdio'||(!s.artifact&&!s.bundle)||s.envAllow?.length))throw Error('Invalid isolation profile');
  validateWindowsJob(s.windowsJob);if(s.windowsJob!==undefined&&(s.transport!=='stdio'||s.processLimits||s.isolation))throw Error('Windows Job requires stdio without conflicting Linux limits');validateProcessLimits(s.processLimits);if(s.processLimits!==undefined&&s.transport!=='stdio')throw Error('Process limits require local stdio');
  if(s.artifact!==undefined&&(!plain(s.artifact)||s.transport!=='stdio'||typeof s.artifact.file!=='string'||!path.isAbsolute(s.artifact.file)||!(/^[0-9a-f]{64}$/).test(s.artifact.sha256)))throw Error('Invalid artifact pin');
  if(s.bundle!==undefined&&(!plain(s.bundle)||s.artifact||s.transport!=='stdio'||typeof s.bundle.root!=='string'||!path.isAbsolute(s.bundle.root)||!plain(s.bundle.manifest)||typeof s.bundle.manifest.entry!=='string'||!plain(s.bundle.manifest.files)))throw Error('Invalid staged bundle');
  if(s.limits!==undefined){const bounds={callTimeoutMs:[100,900000],maxTotalTimeoutMs:[100,900000],discoveryTimeoutMs:[100,15000],maxTools:[1,1500],maxResultBytes:[1024,2097152],maxArgumentBytes:[256,262144],cooldownMs:[0,60000]};if(!plain(s.limits)||Object.entries(s.limits).some(([k,v])=>!Object.hasOwn(bounds,k)||!Number.isInteger(v)||v<bounds[k][0]||v>bounds[k][1]))throw Error('Invalid server limits');}
  if(s.limits?.maxTotalTimeoutMs!==undefined&&s.limits.maxTotalTimeoutMs<(s.limits.callTimeoutMs??60000))throw Error('Total timeout must be at least the call timeout');
  if(s.modernInput!==undefined&&(typeof s.modernInput!=='boolean'||s.modernInput&&s.protocolEra!=='modern-http'))throw Error('Modern form input opt-in requires modern HTTP');
  if(s.modernInputModes!==undefined&&(!s.modernInput||!Array.isArray(s.modernInputModes)||s.modernInputModes.length>3||new Set(s.modernInputModes).size!==s.modernInputModes.length||s.modernInputModes.some(x=>!['url','sampling','sampling-tools'].includes(x))||s.modernInputModes.includes('sampling-tools')&&!s.modernInputModes.includes('sampling')))throw Error('Invalid reviewed modern input modes');
  if(s.modernTasks!==undefined&&(typeof s.modernTasks!=='boolean'||s.modernTasks&&s.protocolEra!=='modern-http'))throw Error('Tasks opt-in requires modern HTTP');
  if(s.protocolEra!==undefined&&(s.transport!=='http'||s.protocolEra!=='modern-http'))throw Error('Modern protocol opt-in requires HTTP');
  if(s.hostCallbacks!==undefined&&(!Array.isArray(s.hostCallbacks)||s.transport!=='stdio'||s.hostCallbacks.length>4||new Set(s.hostCallbacks).size!==s.hostCallbacks.length||s.hostCallbacks.some(x=>!['sampling','elicitation','sampling-tools','elicitation-url'].includes(x))))throw Error('Invalid legacy host callback opt-in');
  if(s.hostCallbacks?.includes('sampling-tools')&&!s.hostCallbacks.includes('sampling'))throw Error('Sampling tools require sampling opt-in');
  if(s.shareProjectRoot!==undefined&&(typeof s.shareProjectRoot!=='boolean'||s.shareProjectRoot&&(s.transport!=='stdio'||!c.project)))throw Error('Root sharing requires a local stdio server and bound project');
  if(s.protocolAccess!==undefined){const a=s.protocolAccess;if(!plain(a)||Object.keys(a).some(k=>!['resources','prompts','resourceTemplates','metadataKeys','completionRefs','subscriptions'].includes(k))||Object.values(a).some(v=>!Array.isArray(v)||v.length>200||new Set(v).size!==v.length||v.some(x=>typeof x!=='string'||!x||x.length>1024||['__proto__','constructor','prototype','progressToken'].includes(x))))throw Error('Invalid protocol access allowlist');if(a.subscriptions?.some(uri=>!(a.resources??[]).includes(uri))||a.subscriptions?.length&&s.transport!=='stdio')throw Error('Subscriptions require explicitly approved stdio resources');}
  if(!plain(s.tools)||Object.entries(s.tools).some(([k,v])=>!k||k.length>128||!['read','approve','deny'].includes(v)||['__proto__','constructor','prototype'].includes(k)))throw Error(`${s.id}: invalid tools policy`);
  if(s.pins!==undefined&&(!plain(s.pins)||Object.entries(s.pins).some(([k,v])=>!own(s.tools,k)||typeof v!=='string'||!/^[0-9a-f]{64}$/.test(v))))throw Error('Invalid schema pins');
 }
 if(c.project!==undefined){const p=c.project;if(!plain(p)||Object.keys(p).some(k=>!['root','rootId','mode','backups','backupId'].includes(k))||!['read','write'].includes(p.mode)||![p.root,p.backups].every(x=>typeof x==='string'&&path.isAbsolute(x)&&!x.includes('\0'))||![p.rootId,p.backupId].every(x=>typeof x==='string'&&/^\d+:\d+$/.test(x)))throw Error('Invalid local project binding');}
 if(c.taskRecovery!==undefined&&(typeof c.taskRecovery!=='boolean'||c.taskRecovery&&!c.project))throw Error('Task recovery requires a bound project and boolean opt-in');
 if(c.executionJournal!==undefined&&(typeof c.executionJournal!=="boolean"||c.executionJournal&&!c.project))throw Error("Execution journal requires a bound project and boolean opt-in");
 if(c.windowsSandbox!==undefined&&(!['isolated','mixed'].includes(c.windowsSandbox)||c.project?.mode!=='write'))throw Error('Windows Sandbox mode requires a writable bound project');
 if(c.windowsSandbox==='isolated'&&c.servers.some(s=>s.enabled))throw Error('Isolated sandbox mode requires all upstream MCP servers disabled');
 if(c.executions!==undefined)validateExecution(c.executions,c.project);
 if(c.hostProof!==undefined&&(typeof c.hostProof!=='string'||!(/^[0-9a-f]{48}$/).test(c.hostProof)||c.servers.length||c.project||c.executions))throw Error('Host proof requires an isolated empty configuration');
 if(c.approvalTimeoutMs!==undefined&&(!Number.isInteger(c.approvalTimeoutMs)||c.approvalTimeoutMs<1000||c.approvalTimeoutMs>120000))throw Error('Invalid approval timeout');
 if(c.mode!==undefined&&!['direct','smart'].includes(c.mode))throw Error('Invalid discovery mode');
 if(c.dashboard!==undefined&&(!plain(c.dashboard)||!Number.isInteger(c.dashboard.port)||c.dashboard.port<0||c.dashboard.port>65535))throw Error('Invalid dashboard port');
 return c;
}
export async function loadConfig(file=defaultPath()){
 try{const {readRegular}=await import('./admin.mjs');return validateConfig(JSON.parse((await readRegular(file)).toString('utf8')));}catch(e){if(e.code==='ENOENT')return {servers:[],dashboard:{port:0}};throw e;}
}
export async function initConfig(file=defaultPath()){
 await fs.mkdir(path.dirname(path.resolve(file)),{recursive:true,mode:0o700});
 await fs.writeFile(file,JSON.stringify({servers:[],dashboard:{port:0}},null,2)+'\n',{flag:'wx',mode:0o600});return file;
}
const dangerousEnv=/^(NODE_OPTIONS|NODE_PATH|LD_PRELOAD|LD_LIBRARY_PATH|DYLD_.*|PYTHONPATH|PYTHONHOME|BASH_ENV|ENV|COMSPEC|GIT_CONFIG.*|SSLKEYLOGFILE|NODE_EXTRA_CA_CERTS|ORIGEN_VAULT_PASSPHRASE|ORIGEN_HTTP_TOKEN)$/i;
export function childEnv(s){const env={};for(const k of ['PATH','Path','SystemRoot','WINDIR','HOME','USERPROFILE','TEMP','TMP','TMPDIR','APPDATA','LOCALAPPDATA',...(s.envAllow||[])])if(!dangerousEnv.test(k)&&own(process.env,k))env[k]=process.env[k];return env;}
