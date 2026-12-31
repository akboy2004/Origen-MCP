// Run local release checks and retain actual results. External gates cannot be cleared here.
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {classifyJson,classifyTap} from '../src/release-evidence.mjs';
import {VERSION} from '../src/config.mjs';
const root=fileURLToPath(new URL('../',import.meta.url));
const node=process.execPath;
async function run(name,args,{json=false,tap=false,timeout=120000,executable=node,python=false}={}){
 return new Promise(resolve=>{let out='',err='',done=false;const started=Date.now();let child;
 const finish=(status,detail)=>{if(done)return;done=true;clearTimeout(timer);resolve({name,status,elapsedMs:Date.now()-started,detail});};
 try{child=spawn(executable,args,{cwd:root,stdio:['ignore','pipe','pipe'],windowsHide:true});}catch(e){resolve({name,status:'failed',detail:e.message});return;}
 const timer=setTimeout(()=>{child.kill();finish('failed','Timeout');},timeout);
 child.stdout.on('data',b=>{out+=b;if(out.length>2*1024*1024){child.kill();finish('failed','Output limit');}});child.stderr.on('data',b=>{err+=b;if(err.length>1024*1024){child.kill();finish('failed','Error output limit');}});
 child.on('error',e=>finish(python&&e.code==='ENOENT'?'skipped':'failed',e.message));child.on('close',code=>{if(done)return;if(code!==0)return finish('failed',`Exit ${code}: ${err.slice(-400)}`);if(json){try{const r=JSON.parse(out);return finish(python&&r.status==='partial'?'partial':classifyJson(r),r);}catch{return finish('failed','Expected JSON result');}}if(tap){const result=classifyTap(out);return finish(result.status,result.counts);}finish('passed',out.slice(-600));});
 });
}
const tests=(await import('node:fs/promises')).readdir(new URL('../tests/',import.meta.url));
const checks=[];checks.push(await run('regression',['--test',...(await tests).filter(x=>x.endsWith('.test.mjs')).map(x=>'tests/'+x)],{tap:true}));checks.push(await run('release manifests',['scripts/verify-release.mjs']));checks.push(await run('stdio local',['src/cli.mjs','probe'],{json:true}));checks.push(await run('HTTP local',['src/cli.mjs','probe-http'],{json:true}));checks.push(await run('protocol matrix',['scripts/protocol-matrix.mjs'],{json:true}));checks.push(await run('synthetic stability',['scripts/soak.mjs','500'],{json:true}));checks.push(await run('Linux isolation',['scripts/isolation-check.mjs'],{json:true}));
checks.push(await run('Independent SDK v2 legacy smoke',['scripts/sdk-probe.mjs'],{json:true}));
for(const suite of ['wheelhouse','windows-job'])checks.push(await run('Python '+suite,['-I','scripts/python-release-check.py',suite],{json:true,python:true,executable:process.platform==='win32'?'python':'python3'}));
const report={version:VERSION,platform:process.platform,node:process.version,generatedAt:new Date().toISOString(),checks,noLocalFailures:checks.every(c=>c.status!=='failed'),localChecksPassed:checks.every(c=>c.status==='passed'),allLocalChecksExecuted:checks.every(c=>c.status==='passed'),productionReady:false,unverifiedExternalGates:['Real ChatGPT Desktop normal Chat Mode on supported account','Real game engine MCP workflows','Windows installer compiled and tested','Native Windows Sandbox VM smoke and Job Object tests on a supported Windows PC','Windows/macOS native isolation and credential tests','Independent security audit','Full SDK and protocol conformance','General npm/Python resolution beyond the restricted offline installers','Public repository and release','Browser smoke on authorized host','24-hour real workload soak']};console.log(JSON.stringify(report,null,2));if(!report.noLocalFailures)process.exitCode=1;
