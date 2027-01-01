// Windows CurrentUser DPAPI. Fixed program, bounded stdin/stdout, no token in argv.
import {spawn} from 'node:child_process';
import path from 'node:path';
import {createHash} from 'node:crypto';
const program=`$ErrorActionPreference = 'Stop'
$stage = 31
try {
 [void][Reflection.Assembly]::Load('System.Security, Version=4.0.0.0, Culture=neutral, PublicKeyToken=b03f5f7f11d50a3a')
 $stage = 32
 $op = [Console]::ReadLine()
 $entropy = [Convert]::FromBase64String([Console]::ReadLine())
 $data = [Convert]::FromBase64String([Console]::ReadLine())
 $stage = 33
 $scope = [System.Security.Cryptography.DataProtectionScope]::CurrentUser
 if ($op -eq 'protect') { $out = [System.Security.Cryptography.ProtectedData]::Protect($data,$entropy,$scope) }
 elseif ($op -eq 'unprotect') { $out = [System.Security.Cryptography.ProtectedData]::Unprotect($data,$entropy,$scope) }
 else { throw 'Invalid operation' }
 $stage = 34
 [Console]::Write([Convert]::ToBase64String($out))
} catch { exit $stage }`;
export const dpapiEntropy=s=>createHash('sha256').update(JSON.stringify(['origen-dpapi-v1',s.id,new URL(s.url).href])).digest();
// Windows PowerShell uses the system program directories to load its built-in modules.
// Pass only OS paths. User-defined module paths and application settings stay out.
function windowsEnv(sys,command){
 const env={SystemRoot:sys,WINDIR:sys,PATH:path.join(sys,'System32'),PSModulePath:path.join(path.dirname(command),'Modules')};
 for(const key of ['TEMP','TMP','USERPROFILE','APPDATA','LOCALAPPDATA','ProgramData','ProgramFiles','ProgramFiles(x86)','PUBLIC'])
  if(process.env[key])env[key]=process.env[key];
 return env;
}
export async function dpapi(op,data,entropy){
 if(process.platform!=='win32')throw Error('DPAPI requires Windows CurrentUser');
 if(!['protect','unprotect'].includes(op)||!Buffer.isBuffer(data)||!data.length||data.length>24576||
    !Buffer.isBuffer(entropy)||entropy.length!==32)throw Error('Invalid DPAPI request');
 const sys=process.env.SystemRoot;
 if(!sys||!path.isAbsolute(sys))throw Error('Windows SystemRoot unavailable');
 const command=path.join(sys,'System32','WindowsPowerShell','v1.0','powershell.exe');
 const args=['-NoLogo','-NoProfile','-NonInteractive','-Command',program];
 return new Promise((resolve,reject)=>{
  const p=spawn(command,args,{windowsHide:true,stdio:['pipe','pipe','ignore'],env:windowsEnv(sys,command)});
  let done=false,size=0;
  const chunks=[];
  const finish=(error,value)=>{
   if(done)return;
   done=true;
   clearTimeout(timer);
   if(error){p.kill();reject(error);}else resolve(value);
  };
  const fail=code=>finish(Object.assign(Error('Windows DPAPI operation failed'),{code}));
  const timer=setTimeout(()=>fail('DPAPI_TIMEOUT'),15000);
  p.on('error',()=>fail('DPAPI_START'));
  p.stdin.on('error',()=>fail('DPAPI_INPUT'));
  p.stdout.on('error',()=>fail('DPAPI_OUTPUT'));
  p.stdout.on('data',b=>{
   size+=b.length;
   if(size>32768)fail('DPAPI_SIZE');else chunks.push(b);
  });
  p.on('close',code=>{
   if(code!==0)return fail(({31:'DPAPI_LOAD',32:'DPAPI_PARSE',33:'DPAPI_CALL',34:'DPAPI_WRITE'})[code]||'DPAPI_EXIT');
   const encoded=Buffer.concat(chunks).toString('utf8');
   if(!/^[A-Za-z0-9+/]+={0,2}$/.test(encoded))return fail('DPAPI_RESPONSE');
   const result=Buffer.from(encoded,'base64');
   if(!result.length||result.toString('base64')!==encoded)return fail('DPAPI_RESPONSE');
   finish(null,result);
  });
  // Three bounded ASCII lines, read directly from stdin. No console logging.
  p.stdin.end([op,entropy.toString('base64'),data.toString('base64'),''].join('\n'),'ascii');
 });
}
