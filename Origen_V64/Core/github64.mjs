// Read only public, bounded metadata from fixed origins. Never evaluate a repository,
// clone its git configuration, or accept a command, credentials or arguments from chat.
import {createHash} from 'node:crypto';
import path from 'node:path';
import fs from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {verifyPrivateWindowsFolder} from './desktop-privacy.mjs';

export class ConnectError extends Error{}
function check(value,message='Unsupported repository format. Use Connect with a verified server instead.'){
 if(!value)throw new ConnectError(message);
}
const hash=x=>createHash('sha256').update(x).digest('hex');
const win=process.platform==='win32';
export function githubPlan(repository){
 check(typeof repository==='string'&&repository.length<=210 && !/[\s?#%\\]/.test(repository));
 const m=/^https:\/\/github\.com\/([A-Za-z0-9][A-Za-z0-9-]{0,38})\/([A-Za-z0-9_.-]{1,104})\/?$/.exec(repository);
 check(m,'Use a public GitHub repository root URL.');
 const repo=m[2].replace(/\.git$/i,'');
 check(/^[a-z0-9_-][a-z0-9_.-]{0,99}$/i.test(repo)&&!repo.endsWith('.')&&!repo.includes('..')&&!/\.git$/i.test(repo));
 const slug=(m[1]+'/'+repo).toLowerCase();
 const alias='gh-'+repo.toLowerCase().replaceAll('.','-').slice(0,32)+'-'+hash(slug).slice(0,10);
 return {engine:'github',tool:'Connect MCP',repository:'https://github.com/'+slug,alias};
}
const registryRepo=(url,repo)=>{
 if(typeof url!=='string')return false;
 return url.toLowerCase().replace(/^git\+/,'').replace(/^git:\/\//,'https://').replace(/\/$/,'').replace(/\.git$/,'')===repo;
};
async function get(url,signal,optional=false){
 const r=await fetch(url,{credentials:'omit',redirect:'error',signal,headers:{'User-Agent':'Origen-MCP-Connect','Accept':'application/json, text/plain'}});
 if(!r.ok){
  await r.body?.cancel();
  if(optional&&r.status===404)return null;
  throw new ConnectError([429,403].includes(r.status)?'Public registry unavailable or rate limited. Wait and check the URL.':'Public repository or release metadata unavailable.');
 }
 const chunks=[];let size=0;
 for await(const chunk of r.body){size+=chunk.length;check(size<=524288,'Metadata or entry exceeds 512 KiB.');chunks.push(chunk);}
 return Buffer.concat(chunks);
}
async function json(url,signal,optional=false){
 const bytes=await get(url,signal,optional);return bytes?JSON.parse(bytes.toString('utf8')):null;
}
export function oneBin(bin){
 const entry=typeof bin==='string'?bin:bin&&Object.keys(bin).length===1?Object.values(bin)[0]:null;
 check(typeof entry==='string'&&entry.length<=180,'A single published server entry is required.');
 const js=entry.replace(/^\.\//,'');
 check(/^(?:[a-z0-9_-]+\/)*[a-z0-9_-][a-z0-9_.-]*\.(?:cjs|mjs|js)$/i.test(js));
 return js;
}
function cleanEnv(home){
 const env={HOME:home,USERPROFILE:home,TMP:home,TEMP:home,TMPDIR:home,LANG:'C.UTF-8'};
 for(const k of ['SystemRoot','WINDIR','PATH','Path'])if(process.env[k])env[k]=process.env[k];
 return env;
}
const exec=promisify(execFile);
async function nodeTools(){
 const npm=path.resolve(path.dirname(process.execPath),win?'node_modules/npm':'../lib/node_modules/npm');
 const pkg=JSON.parse(await fs.readFile(path.join(npm,'package.json'),'utf8'));
 const [major,minor]=pkg.version.split('.').map(Number);
 check(major>11||major===11&&minor>=16,'Use a recent official Node.js release with npm 11.16+.');
 return path.join(npm,'bin','npm-cli.js');
}
async function pythonInfo(data,signal){
 // Only a fixed, bundled parser processes the TOML as data. No setup.py or build step.
 const script=`import sys, tomllib, json
p=tomllib.loads(sys.stdin.buffer.read().decode('utf-8'))['project']
print(json.dumps([p.get('name'),p.get('scripts'),p.get('dependencies',[]),sys.executable]))`;
 const app=win?'py.exe':'python3';
 const argv=[...(win?['-3.12']:[]),'-I','-S','-c',script];
 const {stdout}=await new Promise((resolve,reject)=>{
  const proc=execFile(app,argv,{cwd:path.dirname(process.execPath),env:cleanEnv(path.dirname(process.execPath)),signal,timeout:7000,maxBuffer:65536,windowsHide:true},(err,stdout)=>err?reject(new ConnectError('A Python 3.12 installation and standard pyproject.toml are required.')):resolve({stdout}));
  proc.stdin.on('error',()=>{});proc.stdin.end(data);
 });
 return JSON.parse(stdout);
}
export async function inspectRepository(repo,signal){
 const base=githubPlan(repo),slug=base.repository.slice('https://github.com/'.length);
 const head=await json('https://api.github.com/repos/'+slug+'/commits/HEAD',signal);
 check(typeof head.sha==='string'&&/^[a-f0-9]{40}$/.test(head.sha));
 const raw='https://raw.githubusercontent.com/'+slug+'/'+head.sha+'/';
 const info={...base,commit:head.sha};
 const spec=await json(raw+'origen.mcp.json',signal,true);
 if(spec){
  check(spec.schema===1&&spec.transport==='stdio'&&Object.keys(spec).length===3&&spec.entry==='server.mjs',
    'Use the supported one-file Origen manifest. Command and argument fields are not accepted.');
  const bytes=await get(raw+'server.mjs',signal);
  check(bytes.length>0);
  return {info:{...info,format:'Standalone Node.js',entry:'server.mjs',sha256:hash(bytes)},bytes};
 }
 const pkg=await json(raw+'package.json',signal,true);
 const declaresNode=pkg?.dependencies?.['@modelcontextprotocol/sdk']||pkg?.dependencies?.['@modelcontextprotocol/server']||pkg?.dependencies?.['fastmcp']||pkg?.mcpName;
 if(pkg&&declaresNode&&pkg.bin){
  const name=pkg.name;
  check(typeof name==='string'&&name.length<=180&&/^(?:@[a-z0-9][a-z0-9_.-]*\/)?[a-z0-9][a-z0-9_.-]*$/.test(name));
  const release=await json('https://registry.npmjs.org/'+name.replace('/','%2f')+'/latest',signal);
  check(release.name===name&&registryRepo(release.repository?.url??release.repository,info.repository),
   'The npm release must link back to this exact GitHub repository.');
  const version=release.version,integrity=release.dist?.integrity;
  check(typeof version==='string'&&/^\d{1,8}\.\d{1,8}\.\d{1,8}$/.test(version)&&typeof integrity==='string'&&/^sha512-[A-Za-z0-9+/]{86}==$/.test(integrity));
  const entry=oneBin(release.bin);
  check(entry===oneBin(pkg.bin),'The repo and released package differ in their executable entry.');
  return {info:{...info,format:'npm',name,version,entry,integrity}};
 }
 const toml=await get(raw+'pyproject.toml',signal,true);
 check(toml,'No supported MCP package found at this repository root. Use a published stdio MCP or connect a verified server manually.');
 const [name,scripts,deps,python]=await pythonInfo(toml,signal);
 check(typeof name==='string'&&/^[a-z0-9][a-z0-9_.-]{0,99}$/i.test(name)&&scripts&&Object.keys(scripts).length===1&&deps.some(x=>/^(fastmcp|mcp)(?:\W|$)/i.test(x)),
  'Use a Python MCP with one project script and an mcp or fastmcp dependency.');
 const [command]=Object.keys(scripts),entry=scripts[command];
 check(/^[A-Za-z][\w.-]{0,79}$/.test(command)&&typeof entry==='string'&&/^[a-zA-Z_]\w*(?:\.\w+)*:[a-zA-Z_]\w*$/.test(entry)&&path.isAbsolute(python));
 const py=await json('https://pypi.org/pypi/'+name+'/json',signal);
 const normalizeName=s=>s.toLowerCase().replace(/[-_.]+/g,'-');
 check(typeof py.info.name==='string'&&normalizeName(py.info.name)===normalizeName(name)&&Object.values(py.info.project_urls||{}).some(x=>registryRepo(x,info.repository)),
  'The PyPI package must link back to this exact GitHub repository.');
 const version=py.info.version;
 check(typeof version==='string'&&/^\d+(?:\.\d+){1,3}$/.test(version));
 const wheel=py.urls.find(x=>x.packagetype==='bdist_wheel'&&!x.yanked&&x.filename.endsWith('-py3-none-any.whl'));
 check(wheel&&/^https:\/\/files\.pythonhosted\.org\/packages\/[a-z0-9/]+\/[a-z0-9_.-]+\.whl$/i.test(wheel.url)&&/^[a-f0-9]{64}$/.test(wheel.digests.sha256),
  'A published, compatible Python wheel is required.');
 return {info:{...info,format:'PyPI',name,version,entry,command,sha256:wheel.digests.sha256},url:wheel.url,python};
}

async function npmInstall(dir,info,env,signal){
 const npm=await nodeTools();
 const options=['--ignore-scripts','--no-audit','--no-fund','--no-bin-links','--no-update-notifier','--omit=dev','--fetch-retries=0',
  '--registry=https://registry.npmjs.org/','--allow-git=none','--allow-file=none','--allow-directory=none','--allow-remote=none'];
 await fs.writeFile(path.join(dir,'package.json'),JSON.stringify({private:true,dependencies:{[info.name]:info.version}}),{flag:'wx',mode:0o600});
 const cmd=async args=>exec(process.execPath,[npm,...args,...options],{cwd:dir,env:{...env,npm_config_cache:path.join(env.HOME,'npm'),npm_config_userconfig:path.join(env.HOME,'empty.npmrc'),npm_config_globalconfig:path.join(env.HOME,'global.npmrc')},signal,timeout:90000,windowsHide:true,maxBuffer:1024**2});
 await cmd(['install','--package-lock-only']);
 const lock=JSON.parse(await fs.readFile(path.join(dir,'package-lock.json'),'utf8'));
 validateLock(lock,info);
 await cmd(['ci']);
 const pkgdir=path.join(dir,'node_modules',info.name);
 const pkg=JSON.parse(await fs.readFile(path.join(pkgdir,'package.json'),'utf8'));
 check(pkg.name===info.name&&pkg.version===info.version&&oneBin(pkg.bin)===info.entry);
 return {command:process.execPath,args:[path.join(pkgdir,info.entry)]};
}
export function validateLock(lock,info){
 const entries=Object.entries(lock.packages);
 check(entries.length>1&&entries.length<=601,'This package has too many dependencies.');
 for(const [folder,dep] of entries){
  if(!folder)continue;
  check(!dep.link&&typeof dep.resolved==='string'&&/^https:\/\/registry\.npmjs\.org\/[^?#\\\s]+\.tgz$/.test(dep.resolved)&&
   typeof dep.integrity==='string'&&/^sha512-[a-zA-Z0-9+/]{86}==$/.test(dep.integrity),
   'All dependencies must be public npm tarballs with integrity hashes.');
 }
 const top=lock.packages['node_modules/'+info.name];
 check(top?.version===info.version&&top.integrity===info.integrity,'Version or digest changed. Check the package again.');
}
async function pythonInstall(dir,{info,python,url},env,signal){
 const venv=path.join(dir,'venv');
 const isolated={cwd:dir,env:{...env,PIP_CONFIG_FILE:win?'nul':'/dev/null'},signal,timeout:90000,windowsHide:true,maxBuffer:1024**2};
 await exec(python,['-I','-m','venv','--copies',venv],isolated);
 // Python creates this POSIX alias even with --copies. The managed
 // installation is link-free so every installed file has one stable name.
 if(!win){
  const alias=path.join(venv,'lib64');
  if(await fs.readlink(alias).catch(()=>null)==='lib')await fs.unlink(alias);
 }
 const command=path.join(venv,win?'Scripts/python.exe':'bin/python');
 await exec(command,['-I','-m','pip','--isolated','--disable-pip-version-check','--no-input','install','--only-binary=:all:','--no-cache-dir','--no-compile','--index-url','https://pypi.org/simple/',url+'#sha256='+info.sha256],isolated);
 const script=path.join(dir,'start.py');
 await fs.writeFile(script,`from importlib.metadata import distribution
import sys
dist = distribution(${JSON.stringify(info.name)})
if dist.version != ${JSON.stringify(info.version)}: raise SystemExit(1)
entry, = dist.entry_points.select(group="console_scripts", name=${JSON.stringify(info.command)})
if entry.value != ${JSON.stringify(info.entry)}: raise SystemExit(1)
sys.exit(entry.load()())
`,{flag:'wx',mode:0o600});
 return {command,args:['-I','-B',script]};
}
export async function stageRepository(root,review,signal){
 const parent=path.join(root,'GitHubServers');
 await fs.mkdir(parent,{mode:0o700,recursive:true});
 const stat=await fs.lstat(parent);
 check(stat.isDirectory()&&!stat.isSymbolicLink()&&!path.relative(parent,await fs.realpath(parent))&&(win||(stat.uid===process.getuid()&&!(stat.mode&0o077))));
 await verifyPrivateWindowsFolder(parent);
 const dir=await fs.mkdtemp(path.join(parent,review.info.alias+'-'));
 const home=await fs.mkdtemp(path.join(parent,'tmp-'));
 try{
  const env=cleanEnv(home),{info}=review;
  let source;
  if(info.format==='npm')source=await npmInstall(dir,info,env,signal);
  else if(info.format==='PyPI')source=await pythonInstall(dir,review,env,signal);
  else{
   check(info.format==='Standalone Node.js'&&hash(review.bytes)===info.sha256);
   const file=path.join(dir,'server.mjs');
   await fs.writeFile(file,review.bytes,{flag:'wx',mode:0o600});
   source={command:process.execPath,args:[file]};
  }
  return {id:info.alias,cwd:dir,...source};
 }catch(e){
  await fs.rm(dir,{recursive:true,force:true}).catch(()=>{});
  if(e instanceof ConnectError)throw e;
  throw new ConnectError('Installation failed. Check runtime, package compatibility and network access. No server was added.');
 }finally{await fs.rm(home,{recursive:true,force:true}).catch(()=>{});}
}
