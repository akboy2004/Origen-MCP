// Optional real Linux containment smoke test; creates and removes synthetic files only.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import http from 'node:http';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import {prepareLaunch} from '../src/isolation.mjs';
if(process.platform!=='linux'){console.log(JSON.stringify({status:'skipped',reason:'Linux-only test'}));process.exit(0);}
try{await fs.access('/usr/bin/bwrap',1);}catch{console.log(JSON.stringify({status:'skipped',reason:'Bubblewrap is not installed'}));process.exit(0);}
// Isolation requires a system-installed Node runtime, not NVM or a user-owned binary.
const node=await fs.realpath(process.execPath);
if(!node.startsWith('/usr/')&&!node.startsWith('/bin/')){console.log(JSON.stringify({status:'skipped',reason:'System-installed Node runtime required by isolation profile'}));process.exit(0);}
let root,listener;try{
 root=await fs.mkdtemp(path.join(os.homedir(),'.origen-isolation-test-'));const stage=path.join(root,'stage');await fs.mkdir(stage);const outside=path.join(root,'outside.txt');await fs.writeFile(outside,'synthetic outside sentinel');
 listener=http.createServer((_,res)=>res.end('synthetic local listener'));await new Promise(r=>listener.listen(0,'127.0.0.1',r));const url=`http://127.0.0.1:${listener.address().port}`;
 const source=`import fs from 'node:fs/promises';\nconst deny=async f=>{try{await f();return false;}catch{return true;}};\nconsole.log(JSON.stringify({outsideReadBlocked:await deny(()=>fs.readFile(${JSON.stringify(outside)})),stagedWriteBlocked:await deny(()=>fs.writeFile('new-file','synthetic')),tmpWriteAllowed:!await deny(()=>fs.writeFile('/tmp/origen-smoke','synthetic')),loopbackBlocked:await deny(()=>fetch(${JSON.stringify(url)},{signal:AbortSignal.timeout(1500)}))}));`;
 const file=path.join(stage,'server.mjs');await fs.writeFile(file,source);
 const s={command:node,args:[file],cwd:stage,artifact:{file,sha256:createHash('sha256').update(source).digest('hex')},isolation:'bubblewrap'};const p=await prepareLaunch(s);
 const result=await new Promise((resolve,reject)=>{const c=spawn(p.command,p.args,{cwd:p.cwd,env:p.env,stdio:['ignore','pipe','pipe']});let out='',err='';const timer=setTimeout(()=>{c.kill('SIGKILL');reject(Error('Containment test timed out'));},10000);c.stdout.on('data',b=>out+=b);c.stderr.on('data',b=>err+=b);c.on('error',e=>{clearTimeout(timer);reject(e);});c.on('close',code=>{clearTimeout(timer);if(code!==0)return reject(Error('Sandbox did not start or exited unsuccessfully: '+err.slice(0,300)));try{resolve(JSON.parse(out));}catch(e){reject(e);}});});
 if(!Object.values(result).every(x=>x===true))throw Error('Containment expectation failed');console.log(JSON.stringify({status:'passed',...result,scope:'synthetic Linux fixture only'},null,2));
}catch(e){console.error(e.message);process.exitCode=1;}finally{listener?.closeAllConnections();listener?.close();if(root)await fs.rm(root,{recursive:true,force:true});}
