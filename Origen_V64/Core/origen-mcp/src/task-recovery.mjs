// Opt-in local task receipts, never replay original commands. No raw tool arguments or tokens.
import fs from 'node:fs/promises';
import path from 'node:path';
import {checkRoot,checkBackups} from './project.mjs';
import {readRegular} from './admin.mjs';
import {hash} from './policy.mjs';
const ids=/^[a-f0-9]{32}$/, names=/^task-([a-f0-9]{32})\.json$/;
async function root(c){if(!c.taskRecovery||!c.project)throw Error('Task recovery disabled');await checkRoot(c.project);await checkBackups(c.project);return c.project.backups;}
async function file(c,h){if(typeof h!=='string'||!ids.test(h))throw Error('Invalid task receipt ID');return path.join(await root(c),'task-'+h+'.json');}
export async function listTaskReceipts(c){const dir=await root(c),entries=[];let scanned=0,partial=false;const d=await fs.opendir(dir);try{for await(const e of d){if(++scanned>10000){partial=true;break;}const m=names.exec(e.name);if(!m)continue;if(entries.length>=1000){partial=true;break;}entries.push(m[1]);}}finally{await d.close().catch(()=>{});}return {entries,partial};}
export async function checkReceiptCapacity(c){const {entries,partial}=await listTaskReceipts(c);if(partial||entries.length>=1000)throw Error('Task receipt capacity reached; archive locally before dispatch');}
export async function saveTaskReceipt(c,h,t){await checkReceiptCapacity(c);const data={version:1,handle:h,server:t.server,id:t.id,expires:t.expires,configHash:hash(c)};const f=await fs.open(await file(c,h),'wx',0o600);try{await f.writeFile(JSON.stringify(data)+'\n');await f.sync();}finally{await f.close();}}
export async function readTaskReceipt(c,h){const f=await file(c,h),st=await fs.lstat(f);if(!st.isFile()||st.isSymbolicLink()||st.nlink!==1||process.platform!=='win32'&&(st.mode&0o077))throw Error('Invalid task receipt file');const r=JSON.parse((await readRegular(f,4096)).toString('utf8'));if(r?.version!==1||r.handle!==h||r.configHash!==hash(c)||typeof r.server!=='string'||!c.servers.some(s=>s.id===r.server&&s.enabled&&s.modernTasks)||typeof r.id!=='string'||!/^[\x21-\x7e]{1,256}$/.test(r.id)||!Number.isSafeInteger(r.expires)||r.expires<=Date.now()||r.expires>Date.now()+86400000)throw Error('Task receipt expired, invalid or configuration changed');return r;}
export async function taskReceiptInventory(c){const {entries,partial}=await listTaskReceipts(c);return {handles:entries.sort().slice(0,1000),partial,notice:'Local receipts may be expired or invalid. Recovery requires approval and a fresh upstream status query.'};}
