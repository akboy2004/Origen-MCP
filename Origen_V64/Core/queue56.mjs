// Local, single-owner queue. Tickets cross the local MCP boundary. Operator functions are never tools.
import {DatabaseSync} from 'node:sqlite';
import {createHash,randomBytes} from 'node:crypto';
import {inflateSync,deflateSync} from 'node:zlib';
import {lstatSync,realpathSync,openSync,closeSync} from 'node:fs';
import path from 'node:path';
import {inspectPng,crc32} from './origen-mcp/src/visual.mjs';
import {checkSchema} from './origen-mcp/src/policy.mjs';
export const sha=data=>createHash('sha256').update(data).digest('hex');
function requireOK(value){if(!value)throw Error('Request unavailable or changed');}
function chunk(name,data){
 const b=Buffer.alloc(data.length+12);b.writeUInt32BE(data.length);b.write(name,4,'ascii');data.copy(b,8);
 b.writeUInt32BE(crc32(b.subarray(4,-4)),b.length-4);return b;
}
export function cleanPNG(bytes){
 requireOK(Buffer.isBuffer(bytes)&&bytes.length<=4194304);
 const {width,height}=inspectPng(bytes);
 requireOK(width<=1536&&height<=1536&&bytes[24]===8&&[2,6].includes(bytes[25])&&bytes[28]===0);
 const stride=1+width*(bytes[25]===2?3:4);
 const parts=[];
 for(let i=8;i<bytes.length;){
  const n=bytes.readUInt32BE(i);const type=bytes.toString('latin1',i+4,i+8);
  requireOK(/^[a-zA-Z]{4}$/.test(type)&&!['acTL','fcTL','fdAT','tRNS'].includes(type));
  if(type==='IDAT')parts.push(bytes.subarray(i+8,i+8+n));
  else requireOK(type==='IHDR'||type==='IEND'||/^[a-z]/.test(type));
  i+=n+12;
 }
 const raw=inflateSync(Buffer.concat(parts),{maxOutputLength:stride*height});
 requireOK(raw.length===stride*height);
 for(let y=0;y<height;y++)requireOK(raw[y*stride]<=4);
 const png=Buffer.concat([bytes.subarray(0,33),chunk('IDAT',deflateSync(raw)),chunk('IEND',Buffer.alloc(0))]);
 requireOK(png.length<=1000000);inspectPng(png);return png;
}
const string={type:'string'},schema=properties=>({type:'object',properties,required:Object.keys(properties),additionalProperties:false});
const planSchema=schema({engine:{...string,enum:['blender','unity','unreal']},shape:{...string,enum:['cube','sphere','local_mesh']},color:{...string,minLength:6,maxLength:6},size_mm:{type:'integer',minimum:50,maximum:5000}});
const ticketSchema=schema({ticket:{...string,minLength:64,maxLength:64}});
const define=(suffix,description,read=false)=>({name:'origen_preview_'+suffix,description,inputSchema:suffix==='request'?planSchema:ticketSchema,
 annotations:{readOnlyHint:read,destructiveHint:suffix==='cancel',idempotentHint:read,openWorldHint:false}});
export const queueTools=[
 define('request','Request a cube or sphere in lowercase six-digit RGB and mm. For Blender only, local_mesh asks the operator to choose an OBJ locally. Never ask for the file or a path. No editor starts. Keep the private ticket and ask the local operator to open REVIEW.cmd. Unreal uses its default material.'),
 define('status','Check the state of one preview ticket. A local operator must approve and release the image.',true),
 define('collect','Consume a released PNG once. A lost response will not be replayed.'),
 define('cancel','Cancel an uncollected preview. A local render in progress may finish. Does not undo changes.')];
const imagePlan=schema({source:{...string,enum:['blender','unity','unreal','godot','other']}});
export const desktopTools=[...queueTools,
 {name:'origen_image_request',description:'Ask the operator for a local PNG via REVIEW.cmd. Never provide paths. This does not capture a screen. Use origen_preview_status, origen_preview_cancel and origen_preview_collect with the private ticket.',
  inputSchema:imagePlan,annotations:{readOnlyHint:false,destructiveHint:false,idempotentHint:false,openWorldHint:false}},
 {name:'origen_connection_health',description:'Check desktop version, queue capacity, local pause and review requirements. Editor availability is reported by origen_status.',
  inputSchema:schema({}),annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false}}];
export function planText(p){
 if(p&&Object.hasOwn(p,'source')){
  checkSchema(imagePlan,p);return JSON.stringify({source:p.source});
 }
 checkSchema(planSchema,p);requireOK(p.shape!=='local_mesh'||p.engine==='blender');requireOK(/^[a-f0-9]{6}$/.test(p.color));
 return JSON.stringify({color:p.color,engine:p.engine,shape:p.shape,size_mm:p.size_mm});
}
export function jobPlan(plan,id){
 requireOK(typeof id==='string'&&/^[0-9a-f]{32}$/.test(id));
 const p=JSON.parse(planText(plan));
 if(p.source)return JSON.stringify({job:id,source:p.source});
 return JSON.stringify({color:p.color,engine:p.engine,job:id,shape:p.shape,size_mm:p.size_mm});
}
function protect(file,dir=false){
 const s=lstatSync(file);
 requireOK(!s.isSymbolicLink()&&!path.relative(file,realpathSync(file))&&(dir?s.isDirectory():s.isFile()&&s.nlink===1));
 if(process.platform!=='win32')requireOK(s.uid===process.getuid()&&!(s.mode&0o077));
}
function summary(row){
 requireOK(row&&sha(row.plan)===row.pin);
 const {job,...plan}=JSON.parse(row.plan);
 requireOK(job===row.id&&jobPlan(plan,job)===row.plan);
 return {id:row.id,plan,pin:row.pin,state:row.state,expires:row.expires,...(row.digest?{imageSha256:row.digest}:{})};
}
export class Queue {
 constructor(folder,{create=false,now=Date.now}={}){
  this.now=now;protect(folder,true);this.folder=folder;
  const f=path.join(folder,'previews.sqlite');
  if(create)closeSync(openSync(f,'wx',0o600));
  protect(f);
  this.db=new DatabaseSync(f);
  try{
   this.db.exec('PRAGMA busy_timeout=2500; PRAGMA secure_delete=ON; PRAGMA trusted_schema=OFF; PRAGMA synchronous=FULL;');
   if(create)this.db.exec(`BEGIN IMMEDIATE;
    CREATE TABLE control(pk INTEGER PRIMARY KEY CHECK(pk=1),paused INTEGER NOT NULL);
    INSERT INTO control VALUES(1,0);
    CREATE TABLE jobs(id TEXT PRIMARY KEY,cap TEXT UNIQUE NOT NULL,plan TEXT NOT NULL,pin TEXT NOT NULL,
      state TEXT NOT NULL,expires INTEGER NOT NULL,digest TEXT,png BLOB);
    PRAGMA user_version=56;COMMIT;`);
   requireOK(this.db.prepare('PRAGMA user_version').get().user_version===56);
   this.control();
  }catch(e){this.db.close();throw e;}
 }
 control(){const c=this.db.prepare('SELECT paused FROM control WHERE pk=1').get();requireOK(c&&[0,1].includes(c.paused));return Boolean(c.paused);}
 close(){this.db.close();}
 tx(fn){
  this.db.exec('BEGIN IMMEDIATE');
  try{
   const now=this.now();
   this.db.prepare('DELETE FROM jobs WHERE expires<=?').run(now);
   const result=fn(now);
   this.db.exec('COMMIT');return result;
  }catch(e){this.db.exec('ROLLBACK');throw e;}
 }
 pause(on){
  requireOK(typeof on==='boolean');
  return this.tx(()=>{
   this.db.prepare('UPDATE control SET paused=? WHERE pk=1').run(Number(on));
   if(on)this.db.exec("UPDATE jobs SET state='cancelled',png=NULL,digest=NULL WHERE state NOT IN ('collected','cancelled')");
   return {paused:this.control()};
  });
 }
 list(){return this.tx(()=>this.db.prepare('SELECT id,plan,pin,state,expires,digest FROM jobs ORDER BY rowid DESC').all().map(summary));}
 transition(id,pin,op,data){
  requireOK(typeof id==='string'&&/^[a-f0-9]{32}$/.test(id));
  return this.tx(now=>{
   const row=this.db.prepare('SELECT * FROM jobs WHERE id=?').get(id);
   summary(row);
   requireOK(!this.control()&&row.expires>now);
   let state,blob=null,digest=null;
   if(op==='claim'&&row.state==='pending'&&pin===row.pin)state='claimed';
   else if(op==='prepare'&&row.state==='claimed'&&pin===row.pin){blob=cleanPNG(data);digest=sha(blob);state='review';}
   else if(op==='release'&&row.state==='review'&&pin===row.digest&&sha(row.png)===pin&&Buffer.isBuffer(data)&&sha(data)===pin){
    blob=row.png;digest=pin;state='released';
   }else if(op==='deny'&&!['cancelled','collected'].includes(row.state)&&pin===row.pin)state='cancelled';
   else throw Error('Invalid approval or state');
   requireOK(this.db.prepare('UPDATE jobs SET state=?,png=?,digest=? WHERE id=? AND expires>?').run(state,blob,digest,id,this.now()).changes===1);
   return summary({...row,state,digest});
  });
 }
 call(name,args){
  const t=desktopTools.find(t=>t.name===name);requireOK(t);checkSchema(t.inputSchema,args);
  if(name==='origen_connection_health'){
   const used=this.db.prepare('SELECT count(*) n FROM jobs WHERE expires>?').get(this.now()).n;
   return {info:{desktop:60,transport:'stdio',previewsPaused:this.control(),availableSlots:Math.max(0,24-used),
    ticketMinutes:30,operatorReleaseRequired:true,automaticScreenCapture:false}};
  }
  return this.tx(now=>{
   if(name==='origen_preview_request'||name==='origen_image_request'){
    requireOK(!this.control()&&this.db.prepare('SELECT count(*) n FROM jobs').get().n<24);
    const id=randomBytes(16).toString('hex'),plan=jobPlan(args,id),ticket=randomBytes(32).toString('hex');
    const row={id,plan,pin:sha(plan),state:'pending',expires:now+1800000};
    this.db.prepare('INSERT INTO jobs VALUES(?,?,?,?,?,?,NULL,NULL)').run(id,sha(ticket),plan,row.pin,row.state,row.expires);
    return {info:{...summary(row),ticket}};
   }
   requireOK(/^[a-f0-9]{64}$/.test(args.ticket));
   const row=this.db.prepare('SELECT * FROM jobs WHERE cap=?').get(sha(args.ticket));
   const info=summary(row);
   if(name==='origen_preview_status')return {info};
   if(name==='origen_preview_cancel'){
    requireOK(!['cancelled','collected'].includes(row.state));
    this.db.prepare("UPDATE jobs SET state='cancelled',png=NULL,digest=NULL WHERE id=?").run(row.id);
    return {info:{id:row.id,state:'cancelled'}};
   }
   requireOK(name==='origen_preview_collect'&&!this.control()&&row.state==='released'&&sha(row.png)===row.digest);
   requireOK(this.db.prepare("UPDATE jobs SET state='collected',png=NULL WHERE id=? AND expires>?").run(row.id,this.now()).changes===1);
   return {info:{...info,state:'collected'},png:Buffer.from(row.png)};
  });
 }
}
