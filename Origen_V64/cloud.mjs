// Optional fixed Workers URL. Runs only for the explicit setup-cloud or cloudflare command.
import path from 'node:path';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import {setTimeout as sleep} from 'node:timers/promises';
import {once} from 'node:events';
const dir=fileURLToPath(new URL('.',import.meta.url));
const windows=process.platform==='win32';
const paths=site=>({
 worker:path.join(site.root,'Worker'),
 profile:path.join(site.root,'cloud64.json'),
 python:path.join(site.root,'owner-py',windows?'Scripts/python.exe':'bin/python'),
 state:path.join(site.root,'OwnerState')
});
function check(ok,why){if(!ok)throw Error(why);}
const fingerprint=async file=>createHash('sha256').update(await fs.readFile(file)).digest('hex');
export function workerConfig(host,id){
 const match=/^([a-z][a-z0-9-]{0,47}[a-z0-9])\.([a-z0-9][a-z0-9-]{0,61}[a-z0-9])\.workers\.dev$/.exec(host);
 check(match&&match[0]===host,'Use a dedicated Worker hostname such as origen.my-account.workers.dev');
 check(/^(?:[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i.test(id),'Enter your VPC Service ID, not the tunnel name or token.');
 return {name:match[1],main:'worker.mjs',compatibility_date:'2026-09-01',workers_dev:true,preview_urls:false,
  observability:{enabled:false},vars:{ORIGEN_PUBLIC_URL:'https://'+host},vpc_services:[{binding:'ORIGEN_OWNER',service_id:id}]};
}
function launch(file,args,env,stdio='inherit'){
 return spawn(file,args,{env,cwd:path.join(dir,'Core'),stdio,shell:false,windowsHide:true});
}
function basicEnv(){
 const keys=['SystemRoot','WINDIR','TEMP','TMP','TMPDIR','HOME','USERPROFILE','LOCALAPPDATA','APPDATA','PATH','Path','LANG','PROGRAMFILES','ProgramFiles'];
 return Object.fromEntries(keys.filter(k=>process.env[k]).map(k=>[k,process.env[k]]));
}
async function command(file,args,env){
 const p=launch(file,args,env);
 const [code]=await once(p,'exit');
 check(code===0,'Setup command stopped. Review the Python installation and owner setup instructions.');
}
const privateFile=async (file,data)=>fs.writeFile(file,JSON.stringify(data,null,2)+'\n',{flag:'wx',mode:0o600});
export async function prepare(site,config){
 const p=paths(site);
 const cf=process.env.ORIGEN_CLOUDFLARED;
 if(cf)check(path.isAbsolute(cf)&&await fs.realpath(cf)===cf,'Use the verified absolute cloudflared program path.');
 await fs.mkdir(p.worker,{mode:0o700});
 await fs.copyFile(path.join(dir,'worker.mjs'),path.join(p.worker,'worker.mjs'),fs.constants.COPYFILE_EXCL);
 await privateFile(path.join(p.worker,'wrangler.json'),config);
 await privateFile(p.profile,{host:config.vars.ORIGEN_PUBLIC_URL.slice(8),service:config.vpc_services[0].service_id,
  node:process.execPath,digest:await fingerprint(process.execPath),
  tunnel:cf?{file:cf,digest:await fingerprint(cf)}:null});
}
async function readProfile(site){
 const p=paths(site);
 const saved=JSON.parse(await fs.readFile(p.profile,'utf8').catch(()=>{throw Error('Run ORIGEN.cmd setup-cloud first.');}));
 const config=workerConfig(saved.host,saved.service);
 check(saved.node===process.execPath&&saved.digest===await fingerprint(process.execPath),'Node changed. Review the binary and set up a verified profile.');
 if(saved.tunnel)check(path.isAbsolute(saved.tunnel.file)&&saved.tunnel.digest===await fingerprint(saved.tunnel.file),'Review the changed cloudflared program before reconnecting.');
 return {p,saved,origin:config.vars.ORIGEN_PUBLIC_URL};
}
async function ownerSettings(site){
 const {p,saved,origin}=await readProfile(site);
 const env={...basicEnv(),ORIGEN_PUBLIC_URL:origin,ORIGEN_NODE_PATH:saved.node,ORIGEN_NODE_SHA256:saved.digest,
  ORIGEN_STATE_DIR:process.env.ORIGEN_STATE_DIR||p.state,FASTMCP_HOME:process.env.FASTMCP_HOME||path.join(p.state,'fastmcp')};
 const keys=['ORIGEN_GITHUB_CLIENT_ID','ORIGEN_GITHUB_CLIENT_SECRET','ORIGEN_ALLOWED_USER','ORIGEN_ALLOWED_USER_ID','ORIGEN_AUDIT_KEY'];
 const missing=keys.filter(k=>!process.env[k]);
 check(!missing.length,'Supply these through your local secret manager: '+missing.join(', ')+'. No tunnel started.');
 for(const k of keys)env[k]=process.env[k];
 check(/^[0-9a-f]{64}$/i.test(env.ORIGEN_AUDIT_KEY),'Use a separate 32-byte owner audit key in hex.');
 check(path.isAbsolute(env.ORIGEN_STATE_DIR)&&path.isAbsolute(env.FASTMCP_HOME),'Use stable, private absolute folders for owner and FastMCP state.');
 const python=process.env.ORIGEN_OWNER_PYTHON||p.python;
 check(path.isAbsolute(python)&&(await fs.stat(python).catch(()=>null))?.isFile(),'Install the pinned Python owner environment using setup-cloud.');
 return {p,saved,origin,env,python};
}
export async function setup(site,ask){
 const p=paths(site);
 if(!await fs.stat(p.profile).catch(()=>null)){
  console.log('Use a dedicated Cloudflare Workers VPC HTTP service pointing only to 127.0.0.1 port 8767. See START_CHAT.md.');
  const host=await ask('Fixed Worker hostname, no https or path > ');
  const service=await ask('VPC Service ID (not a tunnel credential) > ');
  await prepare(site,workerConfig(host,service));
 }
 const {origin,saved}=await readProfile(site);
 console.log('Fixed MCP URL: '+origin+'/mcp\nGitHub OAuth callback: '+origin+'/auth/callback');
 console.log('Review and deploy this Worker once using your own Cloudflare account. No public deployment is automatic.');
 console.log('npx wrangler@4.177.0 deploy --config '+JSON.stringify(path.join(p.worker,'wrangler.json')).replaceAll('\\\\','\\'));
 console.log(saved.tunnel?'Foreground cloudflared selected. Provide ORIGEN_TUNNEL_FILE at launch.':'Uses your separately installed cloudflared service.');
 if(!process.env.ORIGEN_OWNER_PYTHON&&!(await fs.stat(p.python).catch(()=>null))){
  if(await ask('Type INSTALL to create an isolated Python 3.12 environment and install the locked owner dependencies, or Enter to finish > ')!=='INSTALL')return;
  const venv=path.dirname(path.dirname(p.python));
  await command(windows?'py.exe':'python3.12',[...(windows?['-3.12']:[]),'-m','venv',venv],basicEnv());
 }
 if(!process.env.ORIGEN_OWNER_PYTHON){
  const lock=windows?'owner62-win312.txt':'owner62-wheels.txt';
  if(await ask('Type PACKAGES to install verified '+lock+' packages from PyPI, or Enter to keep your environment > ')==='PACKAGES'){
   await command(p.python,['-m','pip','install','--require-hashes','--only-binary=:all:','-r',lock],basicEnv());
  }
 }
 const {env,python}=await ownerSettings(site);
 const existing=await fs.stat(env.ORIGEN_STATE_DIR).catch(()=>null);
 if(!existing){
  if(await ask('New owner only. Type INIT to create a fresh private registry or Enter to stop > ')!=='INIT')return;
  await fs.mkdir(env.ORIGEN_STATE_DIR,{mode:0o700});
  await command(python,['-B','bridge_access.py','init'],env);
 }else console.log('Existing state retained. Verify your enrollment. No database was overwritten.');
 console.log('Start with ORIGEN.cmd cloudflare. Follow START_CHAT.md to approve your own OAuth client once.');
 console.log('Optional deployment publishes OAuth and MCP routes in your own Cloudflare account. Check that the Worker name is unused. Do not overwrite another project.');
 if(await ask('Type DEPLOY to publish with Wrangler now or Enter to leave deployment to you > ')==='DEPLOY'){
  const base=path.dirname(process.execPath);
  const npx=path.resolve(base,windows?'node_modules/npm/bin/npx-cli.js':'../lib/node_modules/npm/bin/npx-cli.js');
  const config=path.join(p.worker,'wrangler.json');
  check((await fs.stat(npx).catch(()=>null))?.isFile(),'Run the printed Wrangler command in your own terminal.');
  const reviewed=workerConfig(saved.host,saved.service);
  check(await fs.readFile(config,'utf8')===JSON.stringify(reviewed,null,2)+'\n'&&
   await fingerprint(path.join(p.worker,'worker.mjs'))===await fingerprint(path.join(dir,'worker.mjs')),'Generated files changed. Review deployment manually.');
  const cmd=spawn(process.execPath,[npx,'wrangler@4.177.0','deploy','--config',config],{cwd:p.worker,env:{...basicEnv(),WRANGLER_SEND_METRICS:'false'},stdio:'inherit',shell:false});
  const [code]=await once(cmd,'exit');
  check(code===0,'Wrangler stopped. Check account access and your Worker in Cloudflare before retrying.');
 }
}
export async function enroll(site,ask){
 const {python,env,origin}=await ownerSettings(site);
 console.log('Approve only a new, independently verified OAuth client for '+origin+'. Never enter a secret, ticket or authorization code.');
 const id=await ask('Verified downstream client ID or Enter to cancel > ');
 if(!id)return;
 check(/^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,190}$/.test(id),'Check the client identifier using your private owner settings.');
 if(await ask('Match the ID and owner in your own login request. Type APPROVE to enroll for 7 days > ')!=='APPROVE')return;
 await command(python,['-B','bridge_access.py','enroll','--client',id,'--receipt','review-'+Date.now(),'--days','7'],env);
 await command(python,['-B','bridge_access.py','approve','--client',id],env);
}
export async function start(site,ask){
 const {origin,env,saved,python}=await ownerSettings(site);
 if(saved.tunnel)check(path.isAbsolute(process.env.ORIGEN_TUNNEL_FILE||'')&&(await fs.stat(process.env.ORIGEN_TUNNEL_FILE).catch(()=>null))?.isFile(),'A private tunnel token file is required.');
 console.log('This starts the authenticated owner gateway for '+origin+'. Anyone can reach the sign-in routes when the Worker is live.');
 if(await ask('Type START to enable HTTPS for this session > ')!=='START')return;
 const children=[];
 let ended;
 const stopped=new Promise(r=>{ended=r;});
 function run(file,args,environment){
  const proc=launch(file,args,environment,['ignore','pipe','pipe']);
  children.push(proc);
  proc.on('error',()=>ended('error'));proc.once('exit',()=>ended('exit'));
  proc.stderr.resume();
  return proc;
 }
 async function close(){
  for(const child of [...children].reverse()){
   if(child.exitCode!==null||child.signalCode||!child.pid)continue;
   const exited=once(child,'exit').catch(()=>{});
   child.kill();
   await Promise.race([exited,sleep(2000)]);
   if(child.exitCode===null&&!child.signalCode)child.kill('SIGKILL');
  }
 }
 try{
  const api=run(python,['-B','-u',path.join(dir,'cloud_owner.py')],env);
  let output='';
  const ready=new Promise(ok=>api.stdout.on('data',chunk=>{
   output=(output+chunk.toString()).slice(-1024);
   if(/ORIGEN_READY_64\r?\n/.test(output))ok('ready');
  }));
  const deadline=AbortSignal.timeout(60000);
  const status=await Promise.race([ready,stopped,new Promise(ok=>deadline.addEventListener('abort',()=>ok('timeout')))]);
  check(status==='ready','Owner gateway did not start. Check the pinned environment, owner state and port 8767. See START_CHAT.md.');
  if(saved.tunnel){
   const cf=run(saved.tunnel.file,['tunnel','--no-autoupdate','run','--token-file',process.env.ORIGEN_TUNNEL_FILE],basicEnv());
   cf.stdout.resume();
   check(await Promise.race([stopped,sleep(1000,'running')])==='running','Tunnel process stopped. Verify its installation and private configuration.');
  }
  console.log('Authenticated owner gateway ready locally. Verify the remote connection in your own account.');
  return {endpoint:origin+'/mcp',ended:stopped.then(()=>console.log('Gateway or tunnel exited. Closing Studio.')),close};
 }catch(e){await close();throw e;}
}
