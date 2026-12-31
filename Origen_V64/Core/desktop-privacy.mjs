// Read-only Windows ACL preflight before handling private client settings or backups.
import path from 'node:path';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
const script=`
$ErrorActionPreference = 'Stop'
$allowed = @([Security.Principal.WindowsIdentity]::GetCurrent().User.Value,'S-1-5-18','S-1-5-32-544')
$item = Get-Item -LiteralPath $env:ORIGEN_CHECK_FOLDER -Force
$paths = @($item)
$config = Join-Path $item.FullName 'config.toml'
if (Test-Path -LiteralPath $config) { $paths += Get-Item -LiteralPath $config -Force }
foreach ($p in $paths) {
 if ($p.Attributes -band [IO.FileAttributes]::ReparsePoint) { exit 1 }
 $a = Get-Acl -LiteralPath $p.FullName
 if ($allowed -notcontains $a.GetOwner([Security.Principal.SecurityIdentifier]).Value) { exit 1 }
 $rules = $a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
 if ($rules.Count -eq 0) { exit 1 }
 foreach ($rule in $rules) {
  if ($rule.AccessControlType -eq 'Allow' -and $allowed -notcontains $rule.IdentityReference.Value) { exit 1 }
 }
}
exit 0`;
export async function verifyPrivateWindowsFolder(dir){
 if(process.platform!=='win32')return;
 try{
  const system=path.join(process.env.SystemRoot,'System32');
  if(!/^[A-Za-z]:[\\/]/.test(system))throw Error();
  const ps=path.join(system,'WindowsPowerShell','v1.0','powershell.exe');
  const env={ORIGEN_CHECK_FOLDER:dir,PATH:system,PSModulePath:path.join(path.dirname(ps),'Modules')};
  for(const k of ['SystemRoot','WINDIR','TEMP','TMP','USERPROFILE','LOCALAPPDATA'])if(process.env[k])env[k]=process.env[k];
  await promisify(execFile)(ps,['-NoLogo','-NoProfile','-NonInteractive','-Command',script],{cwd:system,env,windowsHide:true,timeout:12000,maxBuffer:4096});
 }catch{throw Error('Could not confirm private Windows permissions. Check your private folder permissions. No ACL changes made.');}
}
