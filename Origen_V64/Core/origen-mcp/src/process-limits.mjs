// Optional Linux kernel per-process limits, inherited by normal descendants.
// Not a sandbox, aggregate group limit, or Windows Job Object.
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {constants} from 'node:fs';
const launcher='/usr/bin/prlimit';
export function validateProcessLimits(p){if(p===undefined)return;if(!p||typeof p!=='object'||Array.isArray(p)||!Object.keys(p).length||Object.keys(p).some(k=>!['cpuSeconds','addressSpaceMiB'].includes(k))||p.cpuSeconds!==undefined&&(!Number.isSafeInteger(p.cpuSeconds)||p.cpuSeconds<1||p.cpuSeconds>3600)||p.addressSpaceMiB!==undefined&&(!Number.isSafeInteger(p.addressSpaceMiB)||p.addressSpaceMiB<64||p.addressSpaceMiB>65536))throw Error('Invalid reviewed process limits');}
// Rootless Linux can present system files as unmapped UID 65534.
// Require both a local operator pin and a read-only system mount in this case.
async function trustedSystemBinary(st) {
  const pin=process.env.ORIGEN_PRLIMIT_SHA256;
  if(pin===undefined) return st.uid===0;
  if(!/^[0-9a-f]{64}$/.test(pin)||st.size>2**20) return false;
  if(st.uid!==0){
    if(st.uid!==65534||process.getuid()===65534) return false;
    const mounts=(await fs.readFile('/proc/self/mountinfo','utf8')).split('\n').map(line=>line.split(' '));
    const parents=mounts.filter(cols=>cols[4] && cols[4]!=='/' && (launcher===cols[4]||launcher.startsWith(cols[4]+'/')));
    // A container may mount the whole system root read-only with no separate /usr.
    const ro = row => row[5]?.split(',').includes('ro');
    const root = mounts.filter(m=>m[4]==='/');
    if (!parents.some(m=>m[4]==='/usr') && !(root.length===1 && ro(root[0]))) return false;
    if (!parents.every(ro)) return false;
  }
  return createHash('sha256').update(await fs.readFile(launcher)).digest('hex')===pin;
}
export async function limitedLaunch(spec,p){validateProcessLimits(p);if(!p)return spec;if(process.platform!=='linux')throw Error('Linux process limits requested on unsupported OS; no process started');let st;try{st=await fs.lstat(launcher);if(!st.isFile()||st.isSymbolicLink()||!await trustedSystemBinary(st)||(st.mode&0o022)!==0||await fs.realpath(launcher)!==launcher)throw Error('Untrusted launcher');await fs.access(launcher,constants.X_OK);}catch{throw Error('Trusted system prlimit unavailable; no process started');}const args=[];if(p.cpuSeconds!==undefined)args.push(`--cpu=${p.cpuSeconds}:${p.cpuSeconds}`);if(p.addressSpaceMiB!==undefined){const b=p.addressSpaceMiB*1024*1024;args.push(`--as=${b}:${b}`);}return {...spec,command:launcher,args:[...args,'--',spec.command,...spec.args]};}
