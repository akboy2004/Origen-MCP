// Private operator only. MCP cannot choose a binary, path, approval, release or capture.
import path from 'node:path';
import fs from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {createInterface} from 'node:readline/promises';
import {localOBJ} from './obj56.mjs';
import {Queue,cleanPNG,jobPlan,planText,sha} from './queue56.mjs';
import {readRegular} from './origen-mcp/src/admin.mjs';
const run=promisify(execFile);
const put=(f,data)=>fs.writeFile(f,data,{flag:'wx',mode:0o600});
const folder=(site,row)=>{
 if(!/^[a-f0-9]{32}$/.test(row.id))throw Error('Invalid job.');
 return path.join(site.queue,'job-'+row.id);
};
async function checkedFolder(site,row){
 const d=folder(site,row);
 const st=await fs.lstat(d);
 if(!st.isDirectory()||st.isSymbolicLink()||path.relative(d,await fs.realpath(d)))throw Error('Review folder changed.');
 if(sha(await readRegular(path.join(d,'plan.json'),512))!==row.pin)throw Error('Plan changed.');
 return d;
}
export async function pinBlender(exe){
 if(!path.isAbsolute(exe)||!/^blender(\.exe)?$/i.test(path.basename(exe))||path.relative(exe,await fs.realpath(exe))||
    !(await fs.lstat(exe)).isFile()||(process.platform==='win32'&&!/^[a-z]:[\\/]/i.test(exe)))throw Error('Use a trusted, absolute local Blender executable.');
 const hash=createHash('sha256');
 for await(const bytes of createReadStream(exe))hash.update(bytes);
 return hash.digest('hex');
}
export async function claim(q,site,row){
 const text=jobPlan(row.plan,row.id);
 if(sha(text)!==row.pin)throw Error('Plan does not match digest.');
 const dir=folder(site,row);
 await fs.mkdir(dir,{mode:0o700});
 const job=q.transition(row.id,row.pin,'claim');
 await put(path.join(dir,'plan.json'),text);
 return job;
}
export async function capture(q,site,row,bytes){
 const dir=await checkedFolder(site,row);
 const clean=cleanPNG(bytes);
 const file=path.join(dir,'review.png');
 try{await put(file,clean);}
 catch(error){
  if(error.code!=='EEXIST'||!(await readRegular(file,1000000)).equals(clean))throw Error('Different or incomplete review file. Inspect locally.');
 }
 return q.transition(row.id,row.pin,'prepare',bytes);
}
export async function blender(q,site,row,exe,pin,mesh=null){
 if(row.plan.engine!=='blender'||await pinBlender(exe)!==pin)throw Error('Different Blender binary or job.');
 const dir=await checkedFolder(site,row);
 if(!q.list().some(r=>r.id===row.id&&r.state==='claimed'&&r.pin===row.pin))throw Error('Request cancelled or expired.');
 const meshArgs=[];
 if(row.plan.shape==='local_mesh'){
  if(!mesh)throw Error('Choose a local model first.');
  const current=await localOBJ(mesh.file);
  if(current.sourcePin!==mesh.sourcePin||current.pin!==mesh.pin)throw Error('Local model changed after review.');
  await put(path.join(dir,'geometry.json'),current.payload);
  meshArgs.push(current.pin);
 }else if(mesh)throw Error('This job does not take a local mesh.');
 const env={};
 for(const k of ['SystemRoot','WINDIR','TEMP','TMP','HOME','USERPROFILE','LOCALAPPDATA','APPDATA','LANG'])if(process.env[k])env[k]=process.env[k];
 const args=['-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','--python',
  path.join(site.core,'editors','blender_preview56.py'),'--',planText(row.plan),...meshArgs];
 if(!q.list().some(r=>r.id===row.id&&r.state==='claimed'&&r.pin===row.pin))throw Error('Request cancelled or expired.');
 await run(exe,args,{cwd:dir,env,windowsHide:true,timeout:180000,maxBuffer:2*1024*1024});
 return capture(q,site,row,await readRegular(path.join(dir,'preview.png'),4194304));
}
export async function recoverBlender(q,site,row){
 if(row.state!=='claimed'||row.plan.engine!=='blender')throw Error('No interrupted local Blender job.');
 const dir=await checkedFolder(site,row);
 // Require both outputs. Never reopen a .blend, run a process or release anything on recovery.
 const blend=await fs.lstat(path.join(dir,'preview.blend'));
 if(!blend.isFile()||blend.nlink!==1||blend.size<64)throw Error('Incomplete Blender output.');
 const data=await readRegular(path.join(dir,'preview.png'),4194304);
 return capture(q,site,row,data);
}
// Operator chooses the only local input. Neither a path nor file metadata travels over MCP.
export async function stageImage(q,site,row,file){
 if(!row.plan.source||!['pending','claimed'].includes(row.state)||!path.isAbsolute(file)||
    path.extname(file).toLowerCase()!=='.png'||/[\p{Cc}\p{Cf}]/u.test(file)||
    (process.platform==='win32'&&(!/^[a-z]:[\\/]/i.test(file)||file.slice(2).includes(':')))||
    path.relative(file,await fs.realpath(file)))throw Error('Choose a regular local PNG.');
 const stat=await fs.lstat(file);
 if(!stat.isFile()||stat.nlink!==1)throw Error('Choose a single local file.');
 const bytes=await readRegular(file,4194304);
 cleanPNG(bytes);
 const active=row.state==='pending'?await claim(q,site,row):row;
 return capture(q,site,active,bytes);
}
export async function prepareExternal(q,site,row,external=null){
 if(!['unity','unreal'].includes(row.plan.engine))throw Error('External capture requires a reviewed editor plan.');
 let dir=await checkedFolder(site,row);
 if(external!==null){
  if(row.plan.engine!=='unreal'||!path.isAbsolute(external)||/[\p{Cc}\p{Cf}]/u.test(external)||
     (process.platform==='win32'&&(!/^[a-z]:[\\/]/i.test(external)||external.slice(2).includes(':')))||
     !new RegExp('^OrigenV56-'+row.pin.slice(0,12)+'-[0-9]{1,24}$').test(path.basename(external))||
     path.relative(external,await fs.realpath(external))||!(await fs.lstat(external)).isDirectory())
   throw Error('Choose the original local Unreal output directory for this job.');
  dir=external;
 }
 const data=await readRegular(path.join(dir,'capture.png'),4194304);
 const binding=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(await readRegular(path.join(dir,'capture.json'),2048)));
 if(!binding||Array.isArray(binding)||Object.keys(binding).length!==6)throw Error('Unexpected editor receipt.');
 if(binding.job!==row.id||binding.engine!==row.plan.engine||binding.plan_sha256!==row.pin||binding.png_sha256!==sha(data)||
   binding.shape!==row.plan.shape||binding.size_mm!==row.plan.size_mm)throw Error('Capture receipt mismatch. Check the approved plan and image.');
 return capture(q,site,row,data);
}
export async function release(q,site,row,approved){
 if(approved!==row.imageSha256)throw Error('Confirm the displayed image digest.');
 const dir=await checkedFolder(site,row);
 return q.transition(row.id,approved,'release',await readRegular(path.join(dir,'review.png'),1000000));
}
async function suggestedBlender(){
 if(process.platform==='win32'&&process.env.ProgramFiles){
  const dir=path.join(process.env.ProgramFiles,'Blender Foundation');
  try{
   const names=(await fs.readdir(dir)).filter(x=>/^Blender \d+\.\d+$/.test(x)).sort((a,b)=>b.localeCompare(a,undefined,{numeric:true}));
   if(names.length)return path.join(dir,names[0],'blender.exe');
  }catch{}
 }
 return process.platform==='linux'?'/usr/bin/blender':'';
}
export async function review(site){
 if(!process.stdin.isTTY)throw Error('Open REVIEW.cmd on the operator PC.');
 const q=new Queue(site.queue),ui=createInterface({input:process.stdin,output:process.stdout});
 const ask=async prompt=>(await ui.question(prompt)).trim();
 try{
  const rows=q.list().filter(r=>['pending','claimed','review','released'].includes(r.state));
  if(q.control())return console.log('Paused. Use OPTIONS.cmd option 9 to resume new requests.');
  if(!rows.length)return console.log('No pending previews.');
  rows.forEach((r,i)=>console.log((i+1)+'  '+r.id.slice(0,8)+'  '+r.state+'  '+planText(r.plan)));
  const entry=await ask('Choose job number (Enter cancels) > ');
  if(!/^[1-9][0-9]?$/.test(entry)||!rows[Number(entry)-1])return;
  let row=rows[Number(entry)-1];
  const dir=folder(site,row);
  console.log('Job '+row.id+'\nPlan SHA256 '+row.pin+'\n'+planText(row.plan));
  const action=await ask('Continue [y], deny [d] or Enter to exit > ');
  if(action==='d'){q.transition(row.id,row.pin,'deny');return console.log('Cancelled.');}
  if(action!=='y')return;
  if(row.state==='released')return console.log('Ready for one collection.');
  if(row.plan.source&&['pending','claimed'].includes(row.state)){
   console.log('Choose a PNG you intend to share. Check it for private details, including transparent areas. No screen will be captured.');
   const file=await ask('Absolute PNG path (blank cancels) > ');
   if(!file)return;
   row=await stageImage(q,site,row,file);
  }else if(row.state==='pending'){
   if(row.plan.engine==='blender'){
    let mesh=null;
    if(row.plan.shape==='local_mesh'){
     console.log('Use an OBJ you may share as an image. Geometry stays in this private job folder. Materials, names, UVs and normals are discarded. Use Z-up.');
     const file=await ask('Trusted absolute geometry-only .obj path (blank cancels) > ');
     if(!file)return;
     const {pin,sourcePin,vertices,faces}=await localOBJ(file);
     console.log('Local model SHA256 '+sourcePin+'  /  '+vertices+' vertices  /  '+faces+' faces.');
     if(await ask('Use this model for a local preview? Type MODEL > ')!=='MODEL')return;
     mesh={file,pin,sourcePin};
    }
    const suggestion=await suggestedBlender();
    const exe=(await ask('Reviewed absolute Blender path ['+suggestion+'] > '))||suggestion;
    const pin=await pinBlender(exe);
    console.log('Executable SHA256 '+pin);
    if(await ask('Verify this installation. Start a factory-empty background render? [y] > ')!=='y')return;
    row=await claim(q,site,row);
    row=await blender(q,site,row,exe,pin,mesh);
   }else{
    row=await claim(q,site,row);
    console.log('Local plan '+JSON.stringify(path.join(dir,'plan.json')));
    console.log('Use only the V56 helper in a disposable '+row.plan.engine+' scene. Follow START_HERE.md. Reopen REVIEW.cmd after capture. For Unreal you can paste the output folder directly.');
    return;
   }
  }else if(row.state==='claimed'){
   if(row.plan.engine==='blender'){
    console.log('Claimed job. Check that the earlier process has stopped before inspecting its private output. No automatic replay.');
    if(await ask('Use the existing render for local review only? Type RECOVER > ')!=='RECOVER')return;
    row=await recoverBlender(q,site,row);
   }else{
    const external=row.plan.engine==='unreal'?await ask('Paste the absolute Unreal output folder, or Enter for files already in this job > '):'';
    row=await prepareExternal(q,site,row,external||null);
   }
  }
  if(row.state==='review'){
   console.log('Inspect this exact image for private details before release:\n'+path.join(dir,'review.png')+'\nSHA256 '+row.imageSha256);
   if(process.platform==='win32'&&process.env.SystemRoot){
    const explorer=path.join(process.env.SystemRoot,'explorer.exe');
    if(/^[a-z]:[\\/]/i.test(explorer))execFile(explorer,[dir],{windowsHide:true},()=>{});
   }
   if(await ask('Release the PNG to this ticket once? Type RELEASE > ')==='RELEASE'){
    await release(q,site,row,row.imageSha256);console.log('Released. Ask the requesting client to collect it.');
   }
  }
 }finally{ui.close();q.close();}
}
