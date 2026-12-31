// Side-by-side initialization. No host config changes, credential imports or network bootstrap.
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {randomUUID} from 'node:crypto';
import {mkdir,realpath,writeFile,stat} from 'node:fs/promises';
import {dirname,isAbsolute,join,relative,resolve,basename} from 'node:path';
import {fileURLToPath} from 'node:url';
const root=dirname(fileURLToPath(import.meta.url));
try {
  const target=process.argv[2];
  if (process.argv.length!==3||!isAbsolute(target)||resolve(target)!==target||
      !/^[a-z0-9_-][a-z0-9_.-]{0,99}$/i.test(basename(target))||target.endsWith('.')||
      /[\x00-\x1f]/.test(target)||target.startsWith('\\\\')) throw Error();
  const parent=dirname(target);
  if (relative(parent,await realpath(parent))!==''||!relative(root,target)||
      !(relative(root,target).split(/[\\/]/)[0]==='..'||isAbsolute(relative(root,target)))) throw Error();
  const {stdout}=await promisify(execFile)(process.execPath,[join(root,'v52_local_test.mjs')],{timeout:200000});
  const checks=JSON.parse(stdout);
  if (!checks.passed||checks.build!=='V52') throw Error();
  const {initConfig}=await import('./origen-mcp/src/config.mjs');
  const {exportClient}=await import('./origen-mcp/src/client-export.mjs');
  await mkdir(target,{mode:0o700});
  if (relative(target,await realpath(target))!==''||
      (process.platform!=='win32'&&((await stat(target)).mode&0o077))) throw Error();
  const file=await initConfig(join(target,'gateway.json'));
  const entry=join(root,'origen-mcp','src','cli.mjs');
  const clients=[];
  for (const client of ['codex','claude','cursor','vscode','generic']) {
    clients.push(await exportClient(client,entry,file,join(target,client+(client==='codex'?'.toml':'.json'))));
  }
  const receipt={build:checks.build,profileId:randomUUID(),probes:checks.probesPassed,clients,
    serversEnabled:0,hostModified:false,managedEnrollment:false};
  await writeFile(join(target,'receipt.json'),JSON.stringify(receipt,null,2)+'\n',{flag:'wx',mode:0o600});
  console.log(JSON.stringify(receipt,null,2));
} catch {
  console.error('Setup incomplete. Use a new absolute directory outside the package under an existing private parent. Check node v52_local_test.mjs. Inspect any incomplete directory locally.');
  process.exitCode=2;
}
