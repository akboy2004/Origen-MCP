import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import vm from 'node:vm';
import {snapshot} from './ui61/snapshot.mjs';
const src=async ext=>fs.readFile(new URL('./ui61/studio.'+ext,import.meta.url),'utf8');
test('offline report contains only aggregate counts, no external resources',()=>{
 const report=snapshot({jobs:[{id:'PRIVATE_ID',engine:'blender',state:'pending',plan:{private:'PRIVATE_TEXT'}}],paired:2,previews:1,paused:false});
 assert.match(report,/Blender · 1/);assert.match(report,/Awaiting review<b>1/);
 assert.doesNotMatch(report,/PRIVATE|script|https?:|href=|src=/i);
});
test('responsive rules, accessible viewport and sufficient control sizing',async()=>{
 const html=await src('html'),css=await src('css');
 assert.match(html,/width=device-width/);assert.match(css,/min-height:44px/);
 assert.match(css,/max-width:760px/);assert.match(css,/grid-template-columns:minmax\(0,1fr\)/);
 assert.match(css,/overflow-wrap:anywhere/);assert.match(html,/role="status"/);assert.doesNotMatch(await src('js'),/innerHTML|eval\(/);
});
test('dashboard control behavior in an isolated DOM fixture',async()=>{
 class Element{
  constructor(tag){this.tag=tag;this.content=[];this.props={};}
  append(...a){this.content.push(...a);}
  replaceChildren(...a){this.content=a;}
  setAttribute(k,v){this.props[k]=v;}
  get childElementCount(){return this.content.length;}
  *all(){yield this;for(const x of this.content)yield* x.all();}
 }
 const ids=Object.fromEntries([...((await src('html')).matchAll(/id="([^"]+)"/g))].map(m=>[m[1],new Element(m[1])]));
 const ticket={id:'b'.repeat(32),pin:'f'.repeat(64),plan:{steps:[{op:'box',id:'Demo'}]},state:'pending',engine:'unity',expires:Date.now()+40000};
 const state={jobs:[ticket],events:[],paired:0,previews:0,paused:false};let decision=false,requests=0,replaced=false;
 const ctx={document:{getElementById:n=>ids[n],createElement:n=>new Element(n)},location:{hash:'#local'},
  confirm:()=>decision,setInterval:()=>{},history:{replaceState(){replaced=true;}},
  fetch:async(url,opt)=>{
   assert.equal(opt.headers.Authorization,'Bearer local');assert.equal(opt.redirect,'error');
   if(url==='/decision'){
    const data=JSON.parse(opt.body);requests++;
    if(data.op==='approve'){assert.equal(data.pin,ticket.pin);ticket.state='approved';}
    if(data.op==='release'){assert.equal(data.pin,ticket.resultPin);ticket.state='released';}
   }
   if(url==='/pause')state.paused=JSON.parse(opt.body).pause;
   return {ok:true,json:async()=>structuredClone(state)};
  }};
 vm.runInNewContext(await src('js'),ctx);await new Promise(r=>setImmediate(r));
 assert(replaced);const find=s=>[...ids.jobs.all()].find(x=>x.textContent===s);
 await find('Approve plan').onclick();assert.equal(requests,0);
 decision=true;await find('Approve plan').onclick();assert.equal(requests,1);
 assert(find('approved'));ticket.state='review';ticket.result={status:'applied',sample:'<script>'};ticket.resultPin='c'.repeat(64);
 await ids.refresh.onclick();await find('Share result').onclick();assert.equal(requests,2);
 await ids.pause.onclick();assert.equal(state.paused,true);await ids.pause.onclick();assert.equal(state.paused,false);
 ids.history.onclick();assert(find('No finished requests.'));ids.active.onclick();assert(find('released'));
});
