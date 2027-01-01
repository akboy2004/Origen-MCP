// Read-only Windows ACL preflight before handling private client settings or backups.
import path from 'node:path';
import fs from 'node:fs/promises';
import {randomUUID} from 'node:crypto';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
const script=`
$ErrorActionPreference = 'Stop'
$allowed = @([Security.Principal.WindowsIdentity]::GetCurrent().User.Value,'S-1-5-18','S-1-5-32-544')
$item = [IO.DirectoryInfo]::new($env:ORIGEN_CHECK_FOLDER)
$paths = @($item)
$config = [IO.Path]::Combine($item.FullName,'config.toml')
if ([IO.File]::Exists($config)) { $paths += [IO.FileInfo]::new($config) }
foreach ($p in $paths) {
 if ($p.Attributes -band [IO.FileAttributes]::ReparsePoint) { exit 21 }
 $a = $p.GetAccessControl()
 if ($allowed -notcontains $a.GetOwner([Security.Principal.SecurityIdentifier]).Value) { exit 22 }
 $rules = $a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
 if ($rules.Count -eq 0) { exit 23 }
 foreach ($rule in $rules) {
  if ($rule.AccessControlType -eq 'Allow' -and $allowed -notcontains $rule.IdentityReference.Value) { exit 24 }
 }
}
exit 0`;
// Create only a fresh random directory. Existing folders and their ACLs stay untouched.
const createScript=`
$ErrorActionPreference = 'Stop'
$target = $env:ORIGEN_CHECK_FOLDER
if ([IO.Directory]::Exists($target) -or [IO.File]::Exists($target)) { exit 25 }
if (-not [IO.Directory]::Exists([IO.Path]::GetDirectoryName($target))) { exit 26 }
$owner = [Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = [Security.AccessControl.DirectorySecurity]::new()
$acl.SetAccessRuleProtection($true, $false)
$acl.SetOwner($owner)
foreach ($sid in @($owner, [Security.Principal.SecurityIdentifier]::new('S-1-5-18'), [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'))) {
 $rule = [Security.AccessControl.FileSystemAccessRule]::new($sid, 'FullControl', 'ContainerInherit, ObjectInherit', 'None', 'Allow')
 $acl.AddAccessRule($rule)
}
[void][IO.Directory]::CreateDirectory($target, $acl)
`;
async function runFolderCheck(dir,command){
 try{
  const system=path.join(process.env.SystemRoot,'System32');
  if(!/^[A-Za-z]:[\\/]/.test(system))throw Error();
  const ps=path.join(system,'WindowsPowerShell','v1.0','powershell.exe');
  const env={ORIGEN_CHECK_FOLDER:dir,PATH:system,PSModulePath:path.join(path.dirname(ps),'Modules')};
  for(const k of ['SystemRoot','WINDIR','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','ProgramData','ProgramFiles','ProgramFiles(x86)','PUBLIC'])if(process.env[k])env[k]=process.env[k];
  await promisify(execFile)(ps,['-NoLogo','-NoProfile','-NonInteractive','-Command',command],{cwd:system,env,windowsHide:true,timeout:12000,maxBuffer:4096});
 }catch(cause){
  const error=Error('Could not confirm private Windows permissions. Check your private folder permissions. Existing permissions were left unchanged.');
  error.code=({21:'LINK',22:'OWNER',23:'EMPTY_ACL',24:'SHARED_ACL',25:'EXISTS',26:'NO_PARENT'})[cause.code]||
   (command===script?'ACL_CHECK':'ACL_CREATE');
  error.diagnostic={
   status:typeof cause.code==='number'||/^[A-Z_]+$/.test(cause.code||'')?cause.code:null,
   type:/^[a-z]+$/i.test(cause.name)?cause.name:null,
   reason:String(cause.stderr||'').match(/FullyQualifiedErrorId\s*:\s*([a-z0-9,_.-]+)/i)?.[1],
   line:String(cause.stderr||'').match(/At line:(\d+)/)?.[1],
   stderrSize:cause.stderr?.length
  };
  throw error;
 }
}
export async function verifyPrivateWindowsFolder(dir){
 if(process.platform==='win32')await runFolderCheck(dir,script);
}
export async function privateTemp(prefix){
 if(process.platform!=='win32')return fs.mkdtemp(prefix);
 const dir=prefix+randomUUID();
 await runFolderCheck(dir,createScript);
 await verifyPrivateWindowsFolder(dir);
 return dir;
}
