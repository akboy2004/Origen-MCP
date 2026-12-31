// Local-only helper for a single authenticated owner request. No server or admin tool.
import path from 'node:path';
import os from 'node:os';
import {Studio,must} from './studio61.mjs';
import {verifyPrivateWindowsFolder} from './desktop-privacy.mjs';

class OwnerStudio extends Studio {
 init() {
  // No user IDs, client IDs, bearer credentials, or plaintext tickets in this index.
  this.db.exec(`CREATE TABLE IF NOT EXISTS owners62(
      job TEXT PRIMARY KEY, scope TEXT NOT NULL, attempt TEXT UNIQUE NOT NULL);
    CREATE TRIGGER IF NOT EXISTS forget_owner62 AFTER DELETE ON studio61
      BEGIN DELETE FROM owners62 WHERE job=OLD.id; END;
    CREATE TABLE IF NOT EXISTS closing62(scope TEXT PRIMARY KEY, until INTEGER NOT NULL);`);
  this.db.prepare('DELETE FROM closing62 WHERE until<=?').run(this.now());
 }
 event(row,state) {
  if (state==='pending') {
   // Runs inside the same immediate transaction as submission. A racing
   // withdrawal will see the new row or block this request for its lifetime.
   must(this.now()<this.until && this.now()<this.deadline);
   must(!this.db.prepare('SELECT 1 FROM closing62 WHERE scope=? AND until>?').get(this.client,this.now()));
   this.db.prepare('INSERT INTO owners62 VALUES(?,?,?)').run(row.id,this.client,this.attempt);
  }
  super.event(row,state);
 }
 withdraw(scope,attempt) {
  return this.tx(now=>{
   // Reject old pre-authorized submissions throughout their 30 s IPC window.
   // Permanent rejection lives in the enrollment registry.
   if (attempt===null) {
    this.db.prepare('INSERT OR REPLACE INTO closing62 VALUES(?,?)').run(scope,now+30000);
   }
   const rows=this.db.prepare(`SELECT s.* FROM studio61 s JOIN owners62 o ON o.job=s.id
     WHERE o.scope=? AND (? IS NULL OR o.attempt=?)
      AND s.state IN ('pending','approved','running','review','released')`).all(scope,attempt,attempt);
   const counts={verified:true,cancelled:0,uncertain:0};
   for (const r of rows) {
    const state=r.state==='running'?'uncertain':'cancelled';
    this.move(r,state);
    counts[state]++;
   }
   return counts;
  });
 }
}

async function run(){
 let size=0;const chunks=[];
 for await(const b of process.stdin){size+=b.length;must(size<=32768);chunks.push(b);}
 const {scope,until,name,args,attempt,deadline}=JSON.parse(Buffer.concat(chunks));
 const valid=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
 const withdraw=process.argv.length===3&&process.argv[2]==='--withdraw';
 must(valid(scope)&&(valid(attempt)||(withdraw&&attempt===null)));
 if(!withdraw){
  must(process.argv.length===2&&Number.isSafeInteger(until)&&until>Date.now());
  must(Number.isSafeInteger(deadline)&&deadline>Date.now()&&deadline<=Date.now()+30000);
  must(name.startsWith('chat64_origen_')||['origen_studio_capabilities','origen_scene_request','origen_metahuman_request','origen_studio_status','origen_studio_cancel','origen_studio_collect'].includes(name));
 }
 const base=process.platform==='win32'?process.env.LOCALAPPDATA:os.homedir();
 must(path.isAbsolute(base));
 const root=path.join(base,'OrigenMCP-V64'),folder=path.join(root,'Queue');
 await verifyPrivateWindowsFolder(root);await verifyPrivateWindowsFolder(folder);
 const q=new OwnerStudio(folder);
 try{
  q.init();
  if(withdraw){
   process.stdout.write(JSON.stringify(q.withdraw(scope,attempt)));
   return;
  }
  Object.assign(q,{client:scope,until,attempt,deadline});
  must(Date.now()<until&&Date.now()<deadline);
  if(name.startsWith('chat64_origen_')){
   const {ChatAccess}=await import('./chat64.mjs');
   const service=new ChatAccess(q);
   must(Date.now()<until&&Date.now()<deadline);
   process.stdout.write(JSON.stringify(service.call('https',name.slice(7),args)));return;
  }
  const {info}=q.call(name,args);
  process.stdout.write(JSON.stringify(info));
 }finally{q.close();}
}
run().catch(()=>{process.exitCode=2;});
