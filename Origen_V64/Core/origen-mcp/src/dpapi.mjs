// Windows CurrentUser DPAPI. Fixed program, bounded stdin/stdout, no token in argv.
import {spawn} from 'node:child_process';
import path from 'node:path';
import {createHash} from 'node:crypto';
const program=`$ErrorActionPreference = 'Stop'
try {
 Add-Type -AssemblyName System.Security
 $q = [Console]::In.ReadToEnd() | ConvertFrom-Json
 $data = [Convert]::FromBase64String($q.data)
 $entropy = [Convert]::FromBase64String($q.entropy)
 $scope = [Security.Cryptography.DataProtectionScope]::CurrentUser
 if ($q.op -eq 'protect') { $out = [Security.Cryptography.ProtectedData]::Protect($data,$entropy,$scope) }
 elseif ($q.op -eq 'unprotect') { $out = [Security.Cryptography.ProtectedData]::Unprotect($data,$entropy,$scope) }
 else { throw 'Invalid operation' }
 [Console]::Write([Convert]::ToBase64String($out))
} catch { exit 1 }`;
export const dpapiEntropy=s=>createHash('sha256').update(JSON.stringify(['origen-dpapi-v1',s.id,new URL(s.url).href])).digest();
// Windows PowerShell uses the system program directories to load its built-in modules.
// Pass only OS paths. User-defined module paths and application settings stay out.
function windowsEnv(sys,command){
 const env={SystemRoot:sys,WINDIR:sys,PATH:path.join(sys,'System32'),PSModulePath:path.join(path.dirname(command),'Modules')};
 for(const key of ['TEMP','TMP','USERPROFILE','APPDATA','LOCALAPPDATA','ProgramData','ProgramFiles','ProgramFiles(x86)','PUBLIC'])
  if(process.env[key])env[key]=process.env[key];
 return env;
}
export async function dpapi(op,data,entropy){if(process.platform!=='win32')throw Error('DPAPI requires Windows CurrentUser');if(!['protect','unprotect'].includes(op)||!Buffer.isBuffer(data)||!data.length||data.length>24576||!Buffer.isBuffer(entropy)||entropy.length!==32)throw Error('Invalid DPAPI request');const sys=process.env.SystemRoot;if(!sys||!path.isAbsolute(sys))throw Error('Windows SystemRoot unavailable');const command=path.join(sys,'System32','WindowsPowerShell','v1.0','powershell.exe');const args=['-NoLogo','-NoProfile','-NonInteractive','-EncodedCommand',Buffer.from(program,'utf16le').toString('base64')];return new Promise((resolve,reject)=>{const p=spawn(command,args,{windowsHide:true,stdio:['pipe','pipe','ignore'],env:windowsEnv(sys,command)});let done=false,size=0;const chunks=[];const finish=(e,v)=>{if(done)return;done=true;clearTimeout(timer);if(e){p.kill();reject(e);}else resolve(v);};const fail=()=>finish(Error('Windows DPAPI operation failed'));const timer=setTimeout(fail,10000);p.on('error',fail);p.stdin.on('error',fail);p.stdout.on('data',b=>{size+=b.length;if(size>32768)fail();else chunks.push(b);});p.on('close',code=>{const encoded=Buffer.concat(chunks).toString('ascii');if(code!==0||!encoded||!(/^[A-Za-z0-9+/]+={0,2}$/).test(encoded))return fail();const result=Buffer.from(encoded,'base64');if(!result.length||result.toString('base64')!==encoded)return fail();finish(null,result);});p.stdin.end(JSON.stringify({op,data:data.toString('base64'),entropy:entropy.toString('base64')}));});}
