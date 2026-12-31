// Local geometry-only preview. No MTL, textures, commands, URLs or external file references.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {readRegular} from './origen-mcp/src/admin.mjs';
const sha=b=>createHash('sha256').update(b).digest('hex');
function check(v){if(!v)throw Error('Use a local geometry-only OBJ with triangles or quads, under 4 MiB. Omit material files and external references.');}
const number=s=>{
 check(s.length<=32&&/^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]{1,3})?$/.test(s));
 const n=Number(s);check(Number.isFinite(n)&&Math.abs(n)<=1e6);return n;
};
export function parseOBJ(bytes){
 check(Buffer.isBuffer(bytes)&&bytes.length>0&&bytes.length<=4*1024*1024);
 const raw=new TextDecoder('utf-8',{fatal:true}).decode(bytes);
 check(!/[\0-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(raw));
 const vertices=[],faces=[];
 const min=[Infinity,Infinity,Infinity],max=min.map(v=>-v);
 let count=0;
 for(let row of raw.split(/\r?\n/)){
  check(++count<=180000&&row.length<=2048);
  row=row.split('#',1)[0].trim();if(!row)continue;
  const [type,...a]=row.split(/[ \t]+/);
  if(type==='v'){
   check(a.length===3&&vertices.length<50000);
   const xyz=a.map(number);
   for(let i=0;i<3;i++){min[i]=Math.min(min[i],xyz[i]);max[i]=Math.max(max[i],xyz[i]);}
   vertices.push(xyz);
  }else if(type==='f'){
   check([3,4].includes(a.length)&&faces.length<75000);
   const face=a.map(index=>{
    check(/^-?[1-9][0-9]{0,5}(?:\/(?:-?[1-9][0-9]{0,5})?(?:\/-?[1-9][0-9]{0,5})?)?$/.test(index));
    const n=Number(index.split('/')[0]);
    const k=n>0?n-1:vertices.length+n;
    check(k>=0&&k<vertices.length);return k;
   });
   check(new Set(face).size===face.length);faces.push(face);
  }else if(type==='vn'||type==='vt'){
   check(type==='vn'?a.length===3:a.length>=1&&a.length<=3);a.forEach(number);
  }else check(['o','g','s','usemtl'].includes(type)); // Names are discarded.
 }
 const extent=Math.max(...max.map((v,i)=>v-min[i]));
 check(vertices.length>=3&&faces.length&&Number.isFinite(extent)&&extent>1e-6);
 for(const xyz of vertices)for(let i=0;i<3;i++)xyz[i]=(xyz[i]-(max[i]+min[i])/2)/extent;
 const payload=Buffer.from(JSON.stringify({vertices,faces}));
 check(payload.length<=8*1024*1024);
 return {sourcePin:sha(bytes),pin:sha(payload),payload,vertices:vertices.length,faces:faces.length};
}
export async function localOBJ(file){
 check(path.isAbsolute(file)&&/\.obj$/i.test(file)&&!/[\p{Cc}\p{Cf}]/u.test(file));
 if(process.platform==='win32')check(/^[A-Za-z]:[\\/]/.test(file)&&!file.slice(2).includes(':'));
 check(!path.relative(file,await fs.realpath(file)));
 return parseOBJ(await readRegular(file,4*1024*1024));
}
