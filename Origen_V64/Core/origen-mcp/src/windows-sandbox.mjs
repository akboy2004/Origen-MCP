// Disposable Windows Sandbox jobs. Only the reviewed OS controller may launch a VM; no host payload or automatic import.
import fs from 'node:fs/promises';
import path from 'node:path';
import {randomBytes,randomUUID,createHash} from 'node:crypto';
import {checkRoot,checkBackups,readProject,withProjectLock} from './project.mjs';
import {readRegular} from './admin.mjs';
import {setTimeout as delay} from 'node:timers/promises';
const sha=b=>createHash('sha256').update(b).digest('hex');
const id=s=>`${s.dev}:${s.ino}`;
const validId=s=>typeof s==='string'&&/^[a-f0-9]{32}$/.test(s);
const same=(a,b)=>process.platform==='win32'?a.toLowerCase()===b.toLowerCase():a===b;
const xml=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&apos;');
const validHost=p=>typeof p==='string'&&path.isAbsolute(p)&&p.length<=1000&&!/[%\x00-\x1f]/.test(p)&&(process.platform!=='win32'||/^[A-Za-z]:\\/.test(p));
const MAX_LOG=64*1024;
const guestInput='C:\\OrigenInput',guestOutput='C:\\OrigenOutput';
export function sandboxConfig(input,output,memoryMiB=3072){
 if(!validHost(input)||!validHost(output)||!same(path.dirname(input),path.dirname(output))||path.basename(input)!=='input'||path.basename(output)!=='output'||!Number.isInteger(memoryMiB)||memoryMiB<2048||memoryMiB>8192)throw Error('Invalid disposable Sandbox mapping');
 const map=(h,g,ro)=>`<MappedFolder><HostFolder>${xml(h)}</HostFolder><SandboxFolder>${g}</SandboxFolder><ReadOnly>${ro}</ReadOnly></MappedFolder>`;
 return `<?xml version="1.0" encoding="UTF-8"?>\n<Configuration>\n<vGPU>Disable</vGPU><Networking>Disable</Networking><AudioInput>Disable</AudioInput><VideoInput>Disable</VideoInput><PrinterRedirection>Disable</PrinterRedirection><ClipboardRedirection>Disable</ClipboardRedirection><ProtectedClient>Enable</ProtectedClient><MemoryInMB>${memoryMiB}</MemoryInMB>\n<MappedFolders>${map(input,guestInput,true)}${map(output,guestOutput,false)}</MappedFolders>\n<LogonCommand><Command>C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe -NoProfile -NonInteractive -NoExit -EncodedCommand ${Buffer.from("& ([ScriptBlock]::Create([IO.File]::ReadAllText('C:\\OrigenInput\\runner.ps1')))",'utf16le').toString('base64')}</Command></LogonCommand>\n</Configuration>\n`;
}
// Trusted runner resides on the read-only mapping. Guest payload and guest output are untrusted.
const runner=String.raw`$ErrorActionPreference = 'Stop'
$inputRoot = 'C:\OrigenInput'
$outputRoot = 'C:\OrigenOutput'
$tempRoot = Join-Path $env:TEMP ('origen-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tempRoot | Out-Null
$stdout = Join-Path $tempRoot 'stdout.bin'
$stderr = Join-Path $tempRoot 'stderr.bin'
$status = 'runner-error'; $exitCode = $null; $omitted = @()
try {
  $env:ORIGEN_INPUT = $inputRoot
  $env:ORIGEN_WORK = $tempRoot
  $childScript = '[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); $ErrorActionPreference = "Stop"; & ([ScriptBlock]::Create([IO.File]::ReadAllText("C:\OrigenInput\payload.ps1")))'
  $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($childScript))
  $p = Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -ArgumentList @('-NoProfile','-NonInteractive','-EncodedCommand',$encoded) -WorkingDirectory $tempRoot -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru -NoNewWindow
  if (!$p.WaitForExit(60000)) { try { $p.Kill() } catch {}; $status = 'timeout' }
  else { $exitCode = $p.ExitCode; $status = if ($exitCode -eq 0) {'completed'} else {'failed'} }
} catch { $status = 'runner-error' }
foreach ($name in @('stdout','stderr')) {
  try {
    $src = Join-Path $tempRoot ($name + '.bin')
    if (!(Test-Path -LiteralPath $src -PathType Leaf)) { $omitted += $name; continue }
    $data = Get-Item -LiteralPath $src
    if ($data.Length -gt 65536) { $omitted += $name; continue }
    [IO.File]::Copy($src,(Join-Path $outputRoot ($name + '.bin')),$false)
  } catch { $omitted += $name }
}
if ($omitted.Count -gt 0 -and $status -eq 'completed') { $status = 'output-withheld' }
$record = @{status=$status;exitCode=$exitCode;omitted=@($omitted)} | ConvertTo-Json -Compress
[IO.File]::WriteAllText((Join-Path $outputRoot 'result.pending'),$record,([Text.UTF8Encoding]::new($false)))
[IO.File]::Move((Join-Path $outputRoot 'result.pending'),(Join-Path $outputRoot 'result.json'))
Write-Host 'Origen sandbox job ended. CLOSE the Windows Sandbox window to discard the guest before collecting results.'
`;
export const sandboxSmokeScript=String.raw`$canary = Join-Path $env:ORIGEN_INPUT 'canary.txt'
if (([IO.File]::ReadAllText($canary)) -ne 'origen-readonly-canary') { throw 'Read-only canary missing' }
$blocked = $false
try { [IO.File]::WriteAllText($canary,'changed') } catch { $blocked = $true }
if (!$blocked) { throw 'Read-only mapping write unexpectedly succeeded' }
$routes = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue)
$routes6 = @(Get-NetRoute -DestinationPrefix '::/0' -ErrorAction SilentlyContinue)
if ($routes.Count -gt 0 -or $routes6.Count -gt 0) { throw 'Default network route unexpectedly present' }
[IO.File]::WriteAllText((Join-Path $env:ORIGEN_WORK 'guest-only.txt'),'guest scratch')
Write-Output 'ORIGEN_SMOKE: read-only mapping blocked write; no default route; guest scratch write succeeded.'
`;
export function sandboxReview(args){
 if(!args||typeof args!=='object'||Array.isArray(args)||Object.keys(args).some(k=>!['script','files','memoryMiB'].includes(k))||typeof args.script!=='string'||!args.script.trim()||args.script.includes('\0')||Buffer.from(args.script).toString('utf8')!==args.script||Buffer.byteLength(args.script)>32768)throw Error('Invalid or oversized PowerShell script');
 const files=args.files??[];if(!Array.isArray(files)||files.length>12||new Set(files.map(x=>typeof x==='string'?x.toLowerCase():x)).size!==files.length||files.some(x=>typeof x!=='string'||x.length>512||!x))throw Error('Invalid selected file list');
 const memoryMiB=args.memoryMiB??3072;if(!Number.isInteger(memoryMiB)||memoryMiB<2048||memoryMiB>8192)throw Error('Sandbox memory must be 2048–8192 MiB');
 return {script:args.script,files:[...files],memoryMiB,warning:'Stage exact script and named project file copies for Windows Sandbox. Launch manually or use the locally reviewed sandbox-run command. Confirm VM disposal before collection. Writable output folder is untrusted. No automatic host execution or import.'};
}
async function dir(p,expected){const st=await fs.lstat(p);if(!st.isDirectory()||st.isSymbolicLink()||!same(await fs.realpath(p),p)||expected&&id(st)!==expected)throw Error('Sandbox directory changed or redirected');return st;}
async function bounded(p,max){const st=await fs.lstat(p);if(!st.isFile()||st.isSymbolicLink()||st.nlink!==1||!same(await fs.realpath(p),p)||st.size>max)throw Error('Sandbox file not bounded or redirected');const b=await readRegular(p,max);const end=await fs.lstat(p);if(id(end)!==id(st)||end.nlink!==1||end.mtimeMs!==st.mtimeMs||end.ctimeMs!==st.ctimeMs||!same(await fs.realpath(p),p))throw Error('Sandbox file changed');return b;}
async function context(project,jobId){if(!validId(jobId))throw Error('Invalid sandbox job ID');await checkRoot(project);await checkBackups(project);const root=path.join(project.backups,'sandbox-'+jobId);await dir(root);const meta=JSON.parse((await bounded(path.join(root,'job.json'),65536)).toString('utf8'));if(meta.version!==1||meta.jobId!==jobId||meta.projectId!==project.rootId||meta.backupId!==project.backupId||!Array.isArray(meta.files))throw Error('Invalid sandbox receipt');await dir(root,meta.rootIdentity);return {root,meta};}
export async function prepareSandboxJob(project,args,{guard=async()=>true,signal}={}){
 if(project?.mode!=='write')throw Error('Bind a write-enabled project first');const review=sandboxReview(args);
 return withProjectLock(project,async()=>{await checkRoot(project);await checkBackups(project);if(signal?.aborted||!await guard())throw Error('Sandbox preparation cancelled');
 const files=[];for(const f of review.files){const r=await readProject(project,f);const bytes=Buffer.from(r.content,'utf8');if(sha(bytes)!==r.sha256)throw Error('Project file encoding mismatch');files.push({path:f,sha256:r.sha256,bytes});}
 const jobId=randomBytes(16).toString('hex'),root=path.join(project.backups,'sandbox-'+jobId),input=path.join(root,'input'),output=path.join(root,'output');const config=sandboxConfig(input,output,review.memoryMiB);if(signal?.aborted||!await guard())throw Error('Sandbox preparation cancelled');
 await fs.mkdir(root,{mode:0o700});await fs.mkdir(input,{mode:0o700});await fs.mkdir(output,{mode:0o700});const rootIdentity=id(await dir(root)),inputIdentity=id(await dir(input)),outputIdentity=id(await dir(output));
 const write=(p,b)=>fs.writeFile(p,b,{flag:'wx',mode:0o600});
 const contents=[['payload.ps1',Buffer.from(review.script,'utf8')],['runner.ps1',Buffer.from(runner,'utf8')],['canary.txt',Buffer.from('origen-readonly-canary')],...files.map((f,i)=>[`project-${i}.txt`,f.bytes])];
 const fileIndex=files.map((f,i)=>({path:f.path,guestFile:`project-${i}.txt`,sha256:f.sha256,bytes:f.bytes.length}));contents.push(['project-files.json',Buffer.from(JSON.stringify(fileIndex,null,2))]);
 for(const [n,b] of contents)await write(path.join(input,n),b);
 const meta={version:1,jobId,projectId:project.rootId,backupId:project.backupId,rootIdentity,inputIdentity,outputIdentity,files:contents.map(([name,b])=>({name,sha256:sha(b),bytes:b.length})),configHash:sha(config),createdAt:new Date().toISOString()};await write(path.join(root,'job.json'),JSON.stringify(meta));if(signal?.aborted||!await guard())throw Error('Sandbox preparation cancelled before publishing configuration');
 const configPath=path.join(root,'run.wsb');await write(configPath,config);return {jobId,configPath,files:fileIndex,memoryMiB:review.memoryMiB,status:'prepared-not-executed',next:'On Windows open run.wsb yourself or run the locally reviewed sandbox-run command. Confirm VM disposal, then sandbox-collect JOB_ID --closed --reviewed. Never reopen an attempted or collected job.'};});
}
function outputData(b){try{return {encoding:'utf-8',data:new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(b),sha256:sha(b),bytes:b.length};}catch{return {encoding:'base64',data:b.toString('base64'),sha256:sha(b),bytes:b.length};}}
async function verifyInputs(root,meta){const input=path.join(root,'input'),output=path.join(root,'output');await dir(input,meta.inputIdentity);await dir(output,meta.outputIdentity);
 if(sha(await bounded(path.join(root,'run.wsb'),16384))!==meta.configHash)throw Error('Sandbox configuration changed');const names=await fs.readdir(input);if(names.length!==meta.files.length||names.some(n=>!meta.files.some(f=>f.name===n)))throw Error('Unexpected sandbox input files');for(const f of meta.files){if(typeof f.name!=='string'||! /^(?:payload\.ps1|runner\.ps1|canary\.txt|project-files\.json|project-\d{1,2}\.txt)$/.test(f.name)||sha(await bounded(path.join(input,f.name),128*1024))!==f.sha256)throw Error('Sandbox read-only input changed');}return output;}
export async function verifySandboxJob(project,jobId){const {root,meta}=await context(project,jobId);const output=await verifyInputs(root,meta);if((await fs.readdir(output)).length)throw Error('Output folder not empty; do not reopen a job');try{await fs.lstat(path.join(root,'collected.json'));throw Error('Job already collected');}catch(e){if(e.code!=='ENOENT')throw e;}try{await fs.lstat(path.join(root,'managed-launch.json'));throw Error('Managed launch already attempted; never reopen this job');}catch(e){if(e.code!=='ENOENT')throw e;}return {jobId,configPath:path.join(root,'run.wsb'),status:'inputs-verified-not-executed',osIsolationAttested:false};}
export async function collectSandboxJob(project,jobId,{closed=false,guard=async()=>true}={}){
 if(!closed)throw Error('Local owner must close VM before collecting');return withProjectLock(project,async()=>{const {root,meta}=await context(project,jobId);const output=await verifyInputs(root,meta);
 const names=await fs.readdir(output);if(names.length>3||names.some(n=>!['result.json','stdout.bin','stderr.bin'].includes(n)))throw Error('Unexpected guest output; collection refused');
 const r=JSON.parse((await bounded(path.join(output,'result.json'),4096)).toString('utf8'));if(!r||!['completed','failed','timeout','runner-error','output-withheld'].includes(r.status)||!(r.exitCode===null||Number.isInteger(r.exitCode))||!Array.isArray(r.omitted)||new Set(r.omitted).size!==r.omitted.length||r.omitted.some(x=>!['stdout','stderr'].includes(x))||r.status==='completed'&&(r.exitCode!==0||r.omitted.length))throw Error('Malformed guest result');
 const streams={};for(const n of ['stdout','stderr'])if(!r.omitted.includes(n))streams[n]=outputData(await bounded(path.join(output,n+'.bin'),MAX_LOG));
 if(!await guard())throw Error('Configuration changed before collection');const sealed={version:1,jobId,status:'guest-result-collected',guestStatus:r.status,exitCode:r.exitCode,omitted:r.omitted,streams,ownerConfirmedClosed:true,guestOutputUntrusted:true,osIsolationAttested:false,automaticImport:false};await fs.writeFile(path.join(root,'collected.json'),JSON.stringify(sealed),{flag:'wx',mode:0o600});return sealed;});
}
export async function readSandboxJob(project,jobId){const {root}=await context(project,jobId);try{const data=JSON.parse((await bounded(path.join(root,'collected.json'),1024*1024)).toString('utf8'));if(data.version!==1||data.jobId!==jobId||data.status!=='guest-result-collected')throw Error('Invalid collected receipt');return data;}catch(e){if(e.code==='ENOENT')return {jobId,status:'not-collected',next:'Local owner must close VM and collect result. No execution outcome known.'};throw e;}}
export function sandboxTools(c){return ['isolated','mixed'].includes(c.windowsSandbox)&&c.project?.mode==='write'&&process.platform==='win32'?[{name:'origen_sandbox_prepare',description:'Stage reviewed PowerShell code and explicit project file copies for a disposable Windows Sandbox job. Requires manual local launch and collection; never executes on host.',inputSchema:{type:'object',properties:{script:{type:'string',minLength:1,maxLength:32768},files:{type:'array',maxItems:12,items:{type:'string',maxLength:512}},memoryMiB:{type:'integer',minimum:2048,maximum:8192}},required:['script'],additionalProperties:false},annotations:{readOnlyHint:false,destructiveHint:false,idempotentHint:false}},{name:'origen_sandbox_result',description:'Read a locally collected sandbox result without rewriting original output. Guest data is untrusted.',inputSchema:{type:'object',properties:{jobId:{type:'string',minLength:32,maxLength:32}},required:['jobId'],additionalProperties:false},annotations:{readOnlyHint:true}}]:[];}

// One-shot local owner workflow. The injected controller is the reviewed native CLI
// in production, and a deterministic fake in Linux tests. No guest status is trusted
// as evidence of VM shutdown or isolation. Collection remains a separate owner action.
export async function runManagedSandbox(project,jobId,controller,{guard=async()=>true,waitMs=180000,pollMs=500}={}){
 if(!Number.isSafeInteger(waitMs)||waitMs<1||waitMs>300000||!Number.isSafeInteger(pollMs)||pollMs<1||pollMs>2000)throw Error('Invalid managed sandbox deadline');
 return withProjectLock(project,async()=>{
  if(!await guard())throw Error('Configuration changed; no sandbox started');
  await verifySandboxJob(project,jobId);const {root,meta}=await context(project,jobId);const output=await verifyInputs(root,meta);
  const config=await bounded(path.join(root,'run.wsb'),16384);if(sha(config)!==meta.configHash)throw Error('Sandbox configuration changed');
  const existing=await controller.list();if(existing.some(x=>x.status==='running'))throw Error('Another Sandbox is running; no sandbox started or stopped');
  const sandboxId=randomUUID();if(existing.some(x=>x.id===sandboxId))throw Error('Sandbox ID collision');
  if(!await guard())throw Error('Configuration changed; no sandbox started');await verifyInputs(root,meta);
  if((await fs.readdir(output)).length)throw Error('Output folder not empty; no sandbox started');
  // Exclusive durable launch intent before invoking the OS. A failed launch is never retried.
  await fs.writeFile(path.join(root,'managed-launch.json'),JSON.stringify({version:1,jobId,sandboxId,createdAt:new Date().toISOString()}),{flag:'wx',mode:0o600});
  let attempted=false,started=false,stopped=false,outcome='unknown',failure;
  try{
   if(!await guard())throw Error('Configuration changed before start');
   attempted=true;await controller.start(sandboxId,config.toString('utf8'));
   const instances=await controller.list();if(!instances.some(x=>x.id===sandboxId&&x.status==='running')||instances.some(x=>x.id!==sandboxId&&x.status==='running'))throw Error('Managed Sandbox identity not confirmed');
   started=true;await controller.connect(sandboxId);
   const deadline=Date.now()+waitMs;
   while(Date.now()<deadline){
    if(!await guard())throw Error('Configuration changed during sandbox job');
    await dir(output,meta.outputIdentity);
    try{await bounded(path.join(output,'result.json'),4096);outcome='guest-result-present';break;}catch(e){if(e.code!=='ENOENT')throw e;}
    await delay(Math.min(pollMs,Math.max(1,deadline-Date.now())));
   }
   if(outcome==='unknown')outcome='deadline-reached';
  }catch(e){failure=e.message;}
  finally{
   // A start error may have created the requested VM. Never stop by name, PID,
   // guessed ID, or an unrelated instance. Unknown list shapes fail closed.
   try{const rows=await controller.list();const own=rows.find(x=>x.id===sandboxId);if(attempted&&own?.status==='running'){await controller.stop(sandboxId);}const after=await controller.list();stopped=!after.some(x=>x.id===sandboxId&&x.status==='running');}catch(e){failure=[failure,'Shutdown not confirmed: '+e.message].filter(Boolean).join('; ');}
  }
  const receipt={version:1,jobId,sandboxId,started,stopObserved:stopped,outcome,failure:failure??null,osIsolationAttested:false,automaticImport:false,next:stopped?'Confirm VM disposal locally, then sandbox-collect JOB_ID --closed --reviewed.':'Inspect wsb list locally; stop only the recorded Sandbox ID. Do not collect or reopen.'};
  await dir(root,meta.rootIdentity);await fs.writeFile(path.join(root,'managed-end.json'),JSON.stringify(receipt),{flag:'wx',mode:0o600});return receipt;
 });
}
