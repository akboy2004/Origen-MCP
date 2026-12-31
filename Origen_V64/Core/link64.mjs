// Local foreground lifecycle only. Never store, prompt for or log a tunnel credential.
import path from 'node:path';
import {spawn} from 'node:child_process';
import {existsSync,readFileSync,writeFileSync,realpathSync,statSync,unlinkSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {must} from './studio61.mjs';
const profile='origen64';
const receipt=site=>path.join(site.root,'tunnel-profile.json');
const digest=f=>createHash('sha256').update(readFileSync(f)).digest('hex');
const command=process.platform==='win32'?'tunnel-client.exe':'tunnel-client';
export function launchArgs(site,id){
 const script=path.join(site.core,'chatgpt64.mjs');
 must(/^tunnel_[A-Za-z0-9_-]{6,128}$/.test(id)&&!/[\r\n"'$`]/.test(script+process.execPath));
 const quote=f=>'"'+f.replaceAll('\\','/')+'"';
 return ['init','--sample','sample_mcp_stdio_local','--profile',profile,'--tunnel-id',id,
  '--mcp-command',quote(process.execPath)+' '+quote(script)];
}
function invoke(file,args){
 const env=Object.fromEntries(Object.entries(process.env).filter(([key])=>
  /^(PATH|LANG|HOME|TMPDIR|TMP|TEMP|USERPROFILE|LOCALAPPDATA|APPDATA|SystemRoot|WINDIR|ProgramData|CONTROL_PLANE_API_KEY|HTTPS?_PROXY|NO_PROXY|SSL_CERT_FILE|SSL_CERT_DIR|XDG_CONFIG_HOME)$/i.test(key)));
 return spawn(file,args,{stdio:['ignore','inherit','inherit'],env,shell:false});
}
function wait(file,args){
 return new Promise((ok,no)=>{
  const p=invoke(file,args);
  p.once('error',no);p.once('exit',code=>code===0?ok():no(Error('Official tunnel setup did not finish. Check the local profile and permissions.')));
 });
}
export async function link(site,ask){
 if(existsSync(receipt(site)))return;
 console.log('Use the official OpenAI tunnel-client on this PC. A separate restricted runtime key is required in CONTROL_PLANE_API_KEY. Never paste a key here or into chat.');
 if(!process.env.CONTROL_PLANE_API_KEY)throw Error('Missing tunnel runtime environment. CHATGPT.cmd also works in paste mode.');
 const candidate=process.env.PATH.split(path.delimiter).filter(p=>path.isAbsolute(p)).map(p=>path.join(p,command)).find(f=>existsSync(f)&&statSync(f).isFile());
 if(!candidate)throw Error('Install the official tunnel-client on PATH. See CHATGPT.md.');
 const file=realpathSync(candidate),sha=digest(file);
 console.log('Verify official client',JSON.stringify(file),sha);
 const id=await ask('Tunnel ID only, or EXISTING for a reviewed origen64 profile > ');
 const args=id==='EXISTING'?null:launchArgs(site,id);
 if(await ask('Use the private origen64 profile and restart it with CHATGPT.cmd? Type LINK > ')!=='LINK')throw Error('Cancelled.');
 if(args)await wait(file,args);
 await wait(file,['doctor','--profile',profile,'--explain']);
 writeFileSync(receipt(site),JSON.stringify({file,sha}),{flag:'wx',mode:0o600});
}
export function startLink(site){
 const noop=()=>{};
 if(!existsSync(receipt(site)))return noop;
 try{
  const {file,sha}=JSON.parse(readFileSync(receipt(site),'utf8'));
  must(path.isAbsolute(file)&&realpathSync(file)===file&&digest(file)===sha);
  must(process.env.CONTROL_PLANE_API_KEY);
  const p=invoke(file,['run','--profile',profile]);
  p.once('error',()=>console.error('Tunnel unavailable. Use paste mode.'));
  p.once('exit',()=>console.log('Tunnel process ended.'));
  console.log('Starting saved tunnel. Verify active polling in tunnel-client and call origen_ping in ChatGPT.');
  return ()=>{if(p.exitCode===null&&!p.killed)p.kill();};
 }catch{
  console.log('Check the current client fingerprint, profile and runtime key. No tunnel started. Paste mode works offline.');
  return noop;
 }
}
export function unlink(site){
 if(existsSync(receipt(site)))unlinkSync(receipt(site));
 console.log('Local auto-start disabled. Turn off tool sharing in Studio. Remove the plugin, tunnel and key separately if no longer needed.');
}
