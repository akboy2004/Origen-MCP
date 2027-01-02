// Optional native acceptance, private scratch only. Never edits the operator's client.
import {readOAuthVault,writeOAuthVault,readVault} from '../origen-mcp/src/vault.mjs';
import {change,registrationState} from '../connect.mjs';
import {Studio} from '../studio61.mjs';
import {connections} from '../terminal64.mjs';
import {hubGroups} from '../hub64.mjs';
import {startPanel} from '../panel61.mjs';
import {dpapi} from '../origen-mcp/src/dpapi.mjs';
import {locations,configure,disconnect,probe61} from '../install61.mjs';
import os from 'node:os';
import {privateTemp} from '../desktop-privacy.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import {randomBytes} from 'node:crypto';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
const results={windows:process.platform==='win32',privateInstall:false,tools:0,roundtrip:false,dpapiOAuth:false,dpapi:false,jobObjects:false,
  studioRoundTrip:false,dpapiWrongContextDenied:false,windowsSandboxVM:false,signed:false,liveHost:false};
if(!results.windows){
 console.log(JSON.stringify(results));process.exitCode=2;
}else{
 // Match the real install parent. CI's workspace temp folder can be shared.
 let folder;
 let step='fixture';
 try{
  folder=await privateTemp(path.join(await fs.realpath(process.env.LOCALAPPDATA||os.tmpdir()),'Origen टेस्ट 64 -'));
  const site=locations(folder),home=path.join(folder,'local-config');
  await fs.mkdir(home);
  const config=path.join(home,'config.toml');
  const oldTarget=path.join(folder,'V61','desktop61.mjs');
  const original=change('# Disposable local host\r\n',false,[],oldTarget).next;
  await fs.writeFile(config,original,{flag:'wx'});
  const started=Date.now();
  step='configure';
  const first=await configure(site,home);
  results.installMs=Date.now()-started;
  step='registration';
  const active=await fs.readFile(config,'utf8');
  results.sideBySide=active.startsWith(original)&&active.includes('origen-v64');
  await fs.appendFile(config,'# external change');
  try{await registrationState(home,site.target);}catch{results.conflictRefused=true;}
  if(!results.conflictRefused||!results.sideBySide||await fs.readFile(config,'utf8')!==active+'# external change')throw Error();
  await fs.writeFile(config,active);
  results.installTwice=(await configure(site,home)).state==="already registered";
  results.backup=(await fs.readFile(first.backup,"utf8"))===original;
  if(!results.installTwice||!results.backup)throw Error();
  results.privateInstall=true;
  step='handshake';
  results.tools=(await probe61(site.target)).length;
  step='studio';
  const q=new Studio(site.queue);
  try{
   const x=q.call('origen_scene_request',{engine:'unity',steps:[{op:'box',id:'Check'}]}).info;
   const panel=await startPanel(q);
   try{
    const {hash,origin}=new URL(panel.url);
    const a=await fetch(origin+'/state',{redirect:'error',signal:AbortSignal.timeout(5000)});
    const b=await fetch(origin+'/state',{headers:{Authorization:'Bearer '+hash.slice(1)},redirect:'error',signal:AbortSignal.timeout(5000)});
    results.studioRoundTrip=a.status===401&&b.ok&&(await b.json()).jobs[0].id===x.id;
    step='connectMcp';
    const file=path.join(folder,'test server.mjs');
    await fs.writeFile(file,`import {createInterface} from 'node:readline';
for await(const line of createInterface({input:process.stdin})){
 const {id,method,params}=JSON.parse(line);
 if(id===undefined)continue;
 const result=method==='initialize'?{protocolVersion:params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'local',version:'1'}}:
  {tools:[{name:'measure',description:'Test tool',inputSchema:{type:'object',properties:{}}}]};
 console.log(JSON.stringify({jsonrpc:'2.0',id,result}));
}`,{flag:'wx'});
    async function local(op,data){
     const reply=await fetch(origin+'/servers/'+op,{
      headers:{Authorization:'Bearer '+hash.slice(1),Origin:origin,'Content-Type':'application/json'},
      method:data?'POST':'GET',body:data?JSON.stringify(data):undefined,signal:AbortSignal.timeout(30000),redirect:'error'});
     if(!reply.ok)throw Error();
     return reply.json();
    }
    const plan=await local('preview',{text:'node "'+file+'"',name:'measurements'});
    if((await local('list')).servers.length!==0)throw Error();
    const connected=await local('confirm',{proof:plan.proof});
    const [saved]=(await local('list')).servers;
    const search=await local('search',{server:saved.server,query:'measure',offset:0});
    await local('remove',{server:saved.server,id:saved.id});
    results.connectMcp=connected.compatible===1&&saved.server==='measurements'&&search.total===1&&
     (await local('list')).servers.length===0;
   }finally{await panel.close();}
   step='terminalMcp';
   const source='node "'+path.join(folder,'test server.mjs')+'"';
   const answers=[source,'',source,'CONNECT','/mcp','/tools measure','/remove test-server','REMOVE','/quit'];
   const prompts=['origen >','Type CONNECT','origen >','Type CONNECT','origen >','origen >','origen >','Type REMOVE','origen >'];
   const io={close(){},async ask(prompt){
    if(!prompts.length||!prompt.includes(prompts.shift()))throw Error('Unexpected prompt.');
    if(answers.length===7&&hubGroups(q).length)throw Error('Unexpected change after cancellation.');
    if(answers.length===5&&hubGroups(q)[0]?.count!==1)throw Error('Discovery did not complete.');
    return answers.shift();
   }};
   await connections(q,{io});
   results.terminalMcp=!answers.length&&hubGroups(q).length===0;
   q.call('origen_studio_cancel',{ticket:x.ticket});
   q.pause(true);
   try{q.call('origen_image_request',{source:'unity'});}catch{results.pauseDenied=true;}
   q.pause(false);
   if(!results.pauseDenied||q.control())throw Error();
  }finally{q.close();}
  step='disconnect';
  await disconnect(site,home,true);
  results.roundtrip=(await fs.readFile(config,'utf8'))===original;
  step='dpapi';
  const sample=randomBytes(32),entropy=randomBytes(32);
  const sealed=await dpapi('protect',sample,entropy);
  results.dpapi=sample.equals(await dpapi('unprotect',sealed,entropy));
  try{await dpapi('unprotect',sealed,randomBytes(32));}catch{results.dpapiWrongContextDenied=true;}
  step='vault';
  const remote={transport:'http',id:'fixture',url:'https://fixture.invalid/mcp',vaultProvider:'dpapi',tokenVault:path.join(folder,'test-vault.json')};
  const bundle={accessToken:randomBytes(24).toString('hex'),refreshToken:randomBytes(24).toString('hex'),profileHash:'a'.repeat(64),expiresAt:Date.now()+120000};
  await writeOAuthVault(remote,bundle);
  const next={...bundle,refreshToken:randomBytes(24).toString('hex')};
  await writeOAuthVault(remote,next,{replace:true});
  let rejected=false;
  try{await readOAuthVault({...remote,id:'changed'});}catch{rejected=true;}
  results.dpapiOAuth=rejected&&(await readVault(remote))===bundle.accessToken&&(await readOAuthVault(remote)).refreshToken===next.refreshToken;
  step='jobObjects';
  const python=process.argv[2]||(process.env.GITHUB_ACTIONS==='true'&&process.env.pythonLocation?
   path.join(process.env.pythonLocation,'python.exe'):undefined);
  if(python&&path.isAbsolute(python)&&/^python(?:3(?:\.\d+)?)?\.exe$/i.test(path.basename(python))){
   const test=fileURLToPath(new URL('../origen-mcp/tests/windows_job_test.py',import.meta.url));
   const {stderr}=await promisify(execFile)(python,['-I',test],{cwd:folder,timeout:90000,windowsHide:true});
   results.jobObjects=/Ran 4 tests/.test(stderr)&&/\bOK\s*$/.test(stderr)&&!stderr.includes('skipped');
  }
 }catch(error){
  results.interrupted=true;
  results.failedStep=step;
  results.diagnostic=error.diagnostic;
  // Report only source locations, never credentials, command lines or user paths.
  results.locations=[...String(error.stack).matchAll(/([\w.-]+\.mjs:\d+:\d+)/g)].slice(0,6).map(m=>m[1]);
  if(/^[A-Z_]+$/.test(error.code||''))results.code=error.code;
 }
 finally{
  if(folder)await fs.rm(folder,{recursive:true,force:true,maxRetries:4,retryDelay:300});
  console.log(JSON.stringify(results,null,2));
  if(results.interrupted||!results.studioRoundTrip||!results.dpapiWrongContextDenied||!results.privateInstall||!results.roundtrip||!results.dpapi||!results.dpapiOAuth||!results.jobObjects||!results.connectMcp||!results.terminalMcp||results.tools!==26)process.exitCode=2;
 }
}
