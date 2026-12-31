// Local-only diagnostics. Verify the archive digest separately before running any code.
import {createHash} from 'node:crypto';
import {readRegular} from './origen-mcp/src/admin.mjs';
import {readdir, readFile} from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('.', import.meta.url));
const run = promisify(execFile);
const manifest = 'SHA256SUMS.txt';
const report = {build:'V52', version:'0.34.0', platform:process.platform,
  passed:false, hostVerified:false, publicReleaseApproved:false, checks:{}};

async function inspect(directory='', seen=new Set()) {
  for (const item of await readdir(join(root, directory), {withFileTypes:true})) {
    const name = directory ? directory+'/'+item.name : item.name;
    if (item.isSymbolicLink()) throw Error();
    if (item.isDirectory()) await inspect(name, seen);
    else if (!item.isFile()) throw Error();
    else if (name !== manifest && !name.match(/(^|\/)__pycache__\/[^/]+\.pyc$/)) seen.add(name);
  }
  return seen;
}

async function verify() {
  const files = await inspect();
  const count = files.size;
  for (const name of ['v52_local_test.mjs','gateway_v52.py','origen-mcp/src/cli.mjs',
                      'origen-mcp/scripts/verify-release.mjs','origen-mcp/scripts/protocol-matrix.mjs']) {
    if (!files.has(name)) throw Error();
  }
  const lines = (await readFile(join(root,manifest),'utf8')).trimEnd().split(/\r?\n/);
  const check = async line => {
    const entry = /^([a-f0-9]{64})  (.+)$/.exec(line);
    if (!entry || !files.delete(entry[2])) throw Error();
    const data=await readRegular(join(root,entry[2]),16*1024**2);
    if(createHash('sha256').update(data).digest('hex')!==entry[1])throw Error();
  };
  for(let i=0;i<lines.length;i+=8)await Promise.all(lines.slice(i,i+8).map(check));
  if (files.size) throw Error();
  return count;
}

async function script(name) {
  const env = {};
  for (const key of ['SystemRoot','WINDIR','TEMP','TMP','TMPDIR','HOME','USERPROFILE','LOCALAPPDATA','APPDATA']) {
    if (process.env[key]) env[key]=process.env[key];
  }
  const {stdout} = await run(process.execPath,[join(root,'origen-mcp','scripts',name)],
    {cwd:root, env, timeout:90000, maxBuffer:65536, windowsHide:true});
  return stdout;
}

let stage='node22';
try {
  if (Number(process.versions.node.split('.')[0])<22) throw Error();
  report.checks[stage]=true;
  stage='manifest';
  report.filesVerified = await verify();
  report.checks[stage]=true;
  stage='releaseMetadata';
  if (!(await script('verify-release.mjs')).startsWith('PASS')) throw Error();
  report.checks[stage]=true;
  stage='localTransports';
  const matrix=JSON.parse(await script('protocol-matrix.mjs'));
  const expected=new Set(['2025-11-25','2025-06-18','2025-03-26','2024-11-05']
    .flatMap(p=>['stdio','streamable-http-subset'].map(t=>p+'/'+t)));
  if (!matrix.passed || matrix.count!==expected.size) throw Error();
  for (const test of matrix.results) {
    if (!expected.delete(test.protocol+'/'+test.transport) || test.passed!==true ||
        test.version!==report.version || test.toolCount!==3 || test.configuredServers.length!==0) throw Error();
    if (test.transport==='streamable-http-subset' &&
        !(test.authentication && test.initializationGuard && test.sessionTermination)) throw Error();
  }
  if (expected.size) throw Error();
  report.probesPassed=matrix.count;
  report.checks[stage]=true;
  report.passed=true;
} catch {
  report.checks[stage]=false;
  report.failedAt=stage;
  process.exitCode=2;
}
console.log(JSON.stringify(report,null,2));
