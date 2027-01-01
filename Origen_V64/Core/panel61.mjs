import {manager} from './add-server64.mjs';
import {githubReviews} from './github-review64.mjs';
import {ChatAccess} from './chat64.mjs';
import {Projects} from './continuity63.mjs';
import http from 'node:http';
import {snapshot} from './ui61/snapshot.mjs';
import path from 'node:path';
import fs from 'node:fs/promises';
import {randomBytes,timingSafeEqual} from 'node:crypto';
import {lstatSync,readFileSync,renameSync,unlinkSync,writeFileSync} from 'node:fs';
import {must} from './studio61.mjs';
import {dispatchHub,hubGroups} from './hub64.mjs';
import {dispatch} from './routes61.mjs';
import {createInterface} from 'node:readline/promises';
const token=()=>randomBytes(32).toString('hex');
const match=(actual,expected)=>{
 const a=Buffer.from(actual||''),b=Buffer.from('Bearer '+expected);
 return a.length===b.length&&timingSafeEqual(a,b);
};
async function body(req){
 must(req.headers['content-type']==='application/json');
 const a=[];let size=0;
 for await(const x of req){size+=x.length;must(size<=32768);a.push(x);}
 return JSON.parse(Buffer.concat(a));
}
const metrics=['created','changed','inspected','vertices','triangles','materials','components','lods','morphs','matched','limited','bones','warnings','width_mm','height_mm','depth_mm','x_mm','y_mm','z_mm','normal_mismatches','crossing_samples','folded_faces','tested_paths','ignored_modifiers','controls','frames','enabled','aligned','tracked'];
function result(input){
 must(input&&['applied','inspected','declined','failed','unsupported','solve_requested','tracking_requested','busy','uncertain'].includes(input.status));
 const out={status:input.status};
 for(const [k,v] of Object.entries(input)){
  if(k==='status')continue;
  if(k==='next_stage'){must(['wait','add_face','review_neutral_capture','review_frames','inspect_fit','inspect_alignment','track_neutral','conform_identity'].includes(v));out[k]=v;continue;}
  if(k==='conformed'){must(typeof v==='boolean');out[k]=v;continue;}
  must(metrics.includes(k)&&Number.isSafeInteger(v)&&Math.abs(v)<=2147483647);out[k]=v;
 }
 return out;
}
function existingSession(file){
 let st;
 try{st=lstatSync(file);}catch(e){if(e.code==='ENOENT')return null;throw e;}
 must(st.isFile()&&!st.isSymbolicLink()&&st.nlink===1&&st.size<=1024);
 must(process.platform==='win32'||(st.uid===process.getuid()&&!(st.mode&0o077)));
 return readFileSync(file,'utf8');
}
export async function startPanel(q,remember=false){
 const projects=new Projects(q),chat=new ChatAccess(q);
 const registry=()=>{
  const groups=hubGroups(q),routes=q.routes();
  return {paired:groups.reduce((sum,g)=>sum+g.count,routes.length),
   registry:[...groups,...routes].map(item=>item.id).join('.')};
 };
 const admin=token(),adapter=token(),record=path.join(q.folder,'studio61.json');
 const assets=new Map();
 for(const [name,type] of [['html','text/html'],['css','text/css'],['js','text/javascript']])
  assets.set(name==='html'?'/':'/studio.'+name,[type,await fs.readFile(new URL('./ui61/studio.'+name,import.meta.url))]);
 let origin,port,closed=false;
 const running=new Set(),github=githubReviews(q),servers=manager(q,github);
 let helper;
 for(const [ext,type] of [['html','text/html'],['css','text/css'],['js','text/javascript']])
  assets.set(ext==='html'?'/servers':'/servers.'+ext,[type,await fs.readFile(new URL('./ui61/servers.'+ext,import.meta.url))]);
 function track(work){
  const pending=work.catch(()=>{}).finally(()=>running.delete(pending));running.add(pending);
 }
 const server=http.createServer(async(req,res)=>{
  const send=(code,data={},type='application/json')=>{
   res.writeHead(code,{'Content-Type':type+'; charset=utf-8','Cache-Control':'no-store','Pragma':'no-cache',
    'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer',
    'Cross-Origin-Resource-Policy':'same-origin','Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"});
   res.end(Buffer.isBuffer(data)?data:JSON.stringify(data));
  };
  try{
   if(closed||req.headers['sec-fetch-site']==='cross-site'||req.headers.host!=='127.0.0.1:'+port||req.headers.origin&&req.headers.origin!==origin)return send(403);
   if(req.url==='/?chat')req.url='/';
   if(req.method==='GET'&&assets.has(req.url)){const [type,bytes]=assets.get(req.url);return send(200,bytes,type);}
   if(req.url.startsWith('/native/')){
    if(req.method!=='POST'||req.headers.origin||!match(req.headers.authorization,adapter))return send(403);
    const d=await body(req);must(!closed);
    if(req.url==='/native/claim'){
     must(['unity','blender','unreal'].includes(d.engine));return send(200,q.claim(d.engine));
    }
    if(req.url==='/native/check'){must(q.live(d));return send(200,{active:true});}
    if(req.url==='/native/result')return send(200,q.complete(d,result(d.result)));
    return send(404);
   }
   if(!match(req.headers.authorization,admin))return send(401);
   if(req.method==='GET'&&req.url==='/servers/list')return send(200,{servers:servers.list(),helper});
   if(req.method==='GET'&&req.url==='/chat-settings')return send(200,chat.settings());
   if(req.method==='GET'&&req.url==='/snapshot'){
    const report=snapshot({jobs:q.overview(),paused:q.control(),...registry(),previews:q.list().filter(x=>['pending','review'].includes(x.state)).length});
    return send(200,{report});
   }
   if(req.method==='GET'&&req.url==='/state')
    return send(200,{github:github.state(),projects:projects.overview(),paused:q.control(),jobs:q.overview(),events:q.log(),...registry(),previews:q.list().filter(x=>['pending','review'].includes(x.state)).length});
   if(req.method!=='POST'||req.headers.origin!==origin)return send(403);
   const d=await body(req);must(!closed);
   if(['/servers/preview','/servers/confirm','/servers/remove','/servers/search'].includes(req.url)){
    req.socket.setTimeout(240000);
    const work=servers.request(req.url.slice(9),d);
    track(work);
    const result=await work;
    return send(result.error?409:200,result);
   }
   if(req.url==='/chat-settings')return send(200,chat.change(d));
   if(req.url==='/chat-search')return send(200,chat.call('paste','origen_find_tools',d));
   if(req.url==='/chat-preview'||req.url==='/chat-queue')return send(200,chat.manual(d.text,req.url==='/chat-queue',d.pin));
   if(req.url==='/project')return send(200,projects.decide(d));
   if(req.url==='/pause'){must(typeof d.pause==='boolean');return send(200,q.pause(d.pause));}
   if(req.url==='/github-inspect'){
    track(github.inspect(d));return send(202,{checking:true});
   }
   if(req.url==='/github-approve'){
    track(github.approve(d));return send(202,{installing:true});
   }
   if(req.url==='/decision'){
    const data=q.decide(d);
    if(['paired','hub'].includes(data.engine)&&data.state==='approved'){
     const call=(data.engine==='hub'?dispatchHub:dispatch)(q,data.id).catch(()=>{}).finally(()=>running.delete(call));running.add(call);
    }
    return send(200,data);
   }
   send(404);
  }catch{send(409,{error:'No approved work or stale decision. Refresh before proceeding.'});}
 });
 server.requestTimeout=10000;server.headersTimeout=5000;server.maxConnections=16;server.timeout=15000;
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});
 port=server.address().port;origin='http://127.0.0.1:'+port;
 const session=JSON.stringify({port,token:adapter,pid:process.pid});
 // Serialize session recovery with claims. Never unlink an active panel's record.
 try{
  q.tx(()=>{
   const raw=existingSession(record);
   if(raw!==null){
    const old=JSON.parse(raw);
    must(Number.isSafeInteger(old.pid)&&old.pid>0&&old.pid<=2147483647);
    try{process.kill(old.pid,0);throw Error('A Studio window is already active.');}
    catch(e){if(e.code!=='ESRCH')throw e;}
    unlinkSync(record);
   }
   chat.revoke();q.endSession(true);
   // A crash while persisting the link must never expose a partial JSON record.
   // Only remove the known staging file inside this queue's write transaction.
   const stage=record+'.pending';
   if(existingSession(stage)!==null)unlinkSync(stage);
   writeFileSync(stage,session,{flag:'wx',mode:0o600,flush:true});
   renameSync(stage,record);
  });
 }catch(e){server.close();throw e;}
 if(remember)chat.resume();
 const heartbeat=setInterval(()=>{try{chat.beat();}catch{/* Lease expires independently. */}},10000);
 heartbeat.unref();
 return {url:origin+'/#'+admin,setHelper(url){helper=url;},async close(){
  if(closed)return;closed=true;servers.close();github.close();clearInterval(heartbeat);
  server.close();server.closeAllConnections();
  try{
   q.tx(()=>{
    if(existingSession(record)===session){
     chat.revoke();q.endSession(true);
     unlinkSync(record);
    }
   });
  }finally{await Promise.allSettled([...running]);}
 }};
}
export async function runPanel(q,chat=false){
 must(process.stdin.isTTY);
 const panel=await startPanel(q,chat);
 const ui=createInterface({input:process.stdin,output:process.stdout});
 try{
  console.log('Open this private link on this computer only. Keep this window open. Never share the URL.\n'+(chat?panel.url.replace('/#','/?chat#'):panel.url));
  await ui.question('Press Enter to close Studio. An already dispatched editor action may finish. ');
 }finally{ui.close();await panel.close();}
}
