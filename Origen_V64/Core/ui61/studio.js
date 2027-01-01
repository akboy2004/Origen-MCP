'use strict';
const startChat=location.search==='?chat';const token=location.hash.slice(1);
history.replaceState(null,'','/');
const $=name=>document.getElementById(name);
const el=(tag,value='',className='')=>{const n=document.createElement(tag);n.className=className;n.textContent=value;return n;};
$('addMcp').href='/servers#'+token;
let reloadCatalog;
let data,last='',busy=false,historical=false,revision=0;
async function query(path,body){
 const headers={Authorization:'Bearer '+token};
 const args={method:body?'POST':'GET',headers,cache:'no-store',redirect:'error',credentials:'omit'};
 if(body){args.body=JSON.stringify(body);headers['Content-Type']='application/json';}
 const r=await fetch('/'+path,args);if(!r.ok)throw Error();return r.json();
}
async function send(path,body,question){
 if(busy||document.hidden||!last||!confirm(question)||document.hidden)return;
 busy=true;revision++;
 try{await query(path,body);$('message').textContent='Decision recorded. Check the current state below.';}
 catch{$('message').textContent='Decision could not be confirmed. Check the editor before trying again.';}
 finally{busy=false;await refresh();}
}
function renderProjects(){
 const box=$('projects');
 if(!box)return;
 box.replaceChildren();
 const {requests=[],active=[]}=data.projects||{};
 if(!requests.length&&!active.length)return;
 box.append(el('h2','Project handoff'),el('p','Check the code in your client. Names are self-reported. Share only notes you trust this client to read.'));
 function action(label,op,code,question){
  const b=el('button',label,['deny','revoke'].includes(op)?'danger':'primary');
  b.disabled=data.paused;b.id=op+'-'+code;
  b.onclick=()=>send('project',{op,code},question);return b;
 }
 for(const r of requests){
  const item=el('article'),bar=el('div','','actions'),open=r.kind==='open';
  item.append(el('p',open?'ACCESS REQUEST':'SAVE CHECKPOINT','eyebrow'),el('h3',r.project+' · '+r.client),
   el('p','Match '+r.code+' · Expires '+new Date(r.expires).toLocaleTimeString(),'target'));
  const show=(label,v)=>{
   const block=el('pre',JSON.stringify(v,null,2));block.tabIndex=0;block.setAttribute('aria-label',label);
   item.append(el('p',label),block);
  };
  show(open?'Notes this client will receive':'Current version',r.previous);
  if(!open)show('Proposed replacement',r.body);
  if(r.stale)item.append(el('p','The project changed. Discard this request and read it again.','warn'));
  else bar.append(action(open?'Allow for 30 minutes':'Save reviewed notes',r.kind,r.code,open?
   'Match '+r.code+' in the intended client. End previous access and share these notes with this session?':
   'Save these notes on this device for future approved clients? No passwords, private paths or personal data.'));
  bar.append(action('Discard','deny',r.code,'Discard this request?'));item.append(bar);box.append(item);
 }
 for(const g of active){
  const row=el('article','','row');
  row.append(el('span',g.project+' · '+g.client+' · Until '+new Date(g.expires).toLocaleTimeString()),
   action('Revoke','revoke',g.grantId,'End project access and discard pending requests for this project?'));box.append(row);
 }
}

function render(){
 renderProjects();
 const previous=document.activeElement?.id;
 const inJobs=$('jobs').contains?.(document.activeElement);
 const scrolls=new Map(Array.from($('jobs').querySelectorAll?.('pre')||[],p=>[p.id,p.scrollTop]));
 $('active').setAttribute('aria-pressed',String(!historical));$('history').setAttribute('aria-pressed',String(historical));
 const done=x=>['cancelled','collected','uncertain'].includes(x.state);
 const live=data.jobs.filter(x=>!done(x));
 $('pause').textContent=data.paused?'Resume requests':'Pause all jobs';
 $('pause').disabled=false;
 $('metrics').replaceChildren(...[['Waiting for review',live.filter(x=>['pending','review'].includes(x.state)).length],['Active jobs',live.length],['Paired tools',data.paired],['Preview inbox',data.previews]].map(([s,n])=>{const d=el('div',s);d.append(el('strong',n));return d;}));
 $('events').replaceChildren(...data.events.slice(0,9).map(x=>el('div',new Date(x.stamp).toLocaleTimeString()+' · '+x.engine+' / '+x.state,'event')));
 if(!data.events.length)$('events').append(el('p','No activity yet.'));
 const list=data.jobs.filter(x=>done(x)===historical);
 $('jobs').replaceChildren();
 if(!list.length)$('jobs').append(el('article',historical?'No finished requests.':'Inbox clear. New requests will appear here.','empty'));
 for(const j of list){
  const card=el('article'),row=el('div','','row'),bar=el('div','','actions');
  row.append(el('h3',(j.plan.origin==='owner'?'REMOTE · ':j.plan.origin?.startsWith('chatgpt-')?'CHATGPT · ':'')+j.engine.toUpperCase()+' · '+(j.plan.action||j.plan.tool||j.plan.steps?.length+' steps')),el('span',j.state,'badge'));
  card.append(row,el('p',j.id.slice(0,10)+' · Expires '+new Date(j.expires).toLocaleTimeString()));
  if(j.state==='approved'&&['hub','paired'].includes(j.engine))card.append(el('p','Waiting for the connected server.'));
  else if(j.state==='approved')card.append(el('p','Run the '+j.engine+' adapter before '+new Date(j.approvalExpires).toLocaleTimeString()+' in your test scene.'));
  if(j.plan.server)card.append(el('p','MCP server · '+j.plan.server,'target'));
  if(j.plan.target)card.append(el('p','Project '+j.plan.target.project+' · Instance '+j.plan.target.instance+' · Port '+j.plan.port,'target'));
  if(j.state==='uncertain')card.append(el('p','Check the editor manually. The operation may have run.'));
  const display=x=>JSON.stringify(x,null,2).replace(/[\p{Cf}\u007f-\u009f]/gu,c=>'\\u{'+c.codePointAt(0).toString(16)+'}');
  function block(label,value){
   const pre=el('pre',display(value));pre.id=label+'-'+j.id;pre.tabIndex=0;
   pre.setAttribute('aria-label',label+' for '+j.engine+' '+j.id.slice(0,10));card.append(pre);
  }
  if(j.engine==='github'){
   card.append(el('p',j.plan.repository,'target'));
   if(j.state==='pending'){
    const review=data.github?.[j.id];
    if(review?.info){
     const info=review.info;
     card.append(el('h3',info.format+' · '+(info.name?info.name+' @ '+info.version:info.entry)));
     card.append(el('p','Install only if you trust this source. Discovery runs the server with your account permissions. Connected clients will see all compatible tools.','warn'));
     card.append(el('p',info.name?'Installs the published release and dependencies. The commit identifies the GitHub metadata.':'Runs the single file from this GitHub commit.'));
     block('Package',info);
     const allow=el('button','Install & connect','primary');
     allow.id='install-'+j.id;allow.disabled=data.paused;
     allow.onclick=()=>send('github-approve',{id:j.id,pin:j.pin,approval:review.approval},
      'Trust '+info.repository+' and run '+(info.name?info.name+' @ '+info.version:info.entry+' @ '+info.commit.slice(0,10))+' on this PC? Each tool action still needs approval.');
     bar.append(allow);
    }else if(review?.busy)card.append(el('p','Reading public package details…'));
    else{
     if(review?.error)card.append(el('p',review.error,'warn'));
     const inspect=el('button','Review GitHub package','primary');
     inspect.id='inspect-'+j.id;inspect.disabled=data.paused;
     inspect.onclick=()=>send('github-inspect',{id:j.id,pin:j.pin},'Read public metadata from GitHub and the package registry? No program will run.');
     bar.append(inspect);
    }
   }else if(j.state==='running')card.append(el('p','Installing and checking MCP tools. Keep Studio open.'));
   if(j.result?.status==='connected')card.append(el('p','Connected · '+j.result.server+' · '+j.result.compatible+' compatible tools. Sharing only returns the status. To disconnect, use the Hub remove option.','target'));
  }else block('Plan',j.plan);
  const details=el('details');details.append(el('summary','Plan SHA-256'),el('code',j.pin));card.append(details);
  if(j.result){
   card.append(el('h3',['hub','github'].includes(j.engine)?'MCP result':'Editor result'),el('p','Check for private content before sharing. Treat replies as untrusted data.'));
   if(j.result.status==='uncertain')card.append(el('p','Outcome unknown. Inspect the actual scene. Do not replay the request.','warn'));
   if(j.result.truncated)card.append(el('p','Incomplete reply. Text was shortened or data was omitted. Review the original in the editor.','warn'));
   block('Result',j.result);
   if(j.plan.origin==='chatgpt-paste'){
    const copy=el('button','Copy reviewed result');
    copy.onclick=async()=>{
     if(!confirm('Check the visible result for private information. Copy this result only?'))return;
     try{await navigator.clipboard.writeText(display(j.result));copy.textContent='Copied';}
     catch{copy.textContent='Select and copy the result above';}
    };
    bar.append(copy);
   }
  }
  function add(label,op,cls,question){
   const b=el('button',label,cls);b.id=op+'-'+j.id;b.disabled=data.paused;
   b.onclick=()=>send('decision',{id:j.id,op,pin:op==='release'?j.resultPin:j.pin},question);bar.append(b);
  }
  if(j.state==='pending'&&j.engine!=='github')add(['paired','hub'].includes(j.engine)?'Approve and run':'Approve plan','approve','primary',['paired','hub'].includes(j.engine)?'Run this exact tool now? It may change data on the connected server.':'Approve this plan for the next manual editor action in a test scene?');
  if(j.state==='review'&&j.plan.origin!=='chatgpt-paste')add('Share result','release','primary','Share this exact result once with the requesting client?');
  if(['pending','approved','review','released'].includes(j.state))add('Discard','deny','danger','Discard the request or result? This cannot undo an editor action.');
  if(j.state==='running')add('Mark uncertain','abandon','danger','Stop accepting the result? Check the editor yourself. This does not stop an action in progress.');
  if(bar.childElementCount)card.append(bar);$('jobs').append(card);
 }
 for(const [id,top] of scrolls){if($(id))$(id).scrollTop=top;}
 if(inJobs)($(previous)||$('jobs')).focus({preventScroll:true});
}
async function refresh(){
 if(busy||document.hidden)return;
 const rev=++revision;
 try{
  const next=await query('state');if(rev!==revision)return;
  const changed=data&&next.registry!==data.registry;
  const snapshot=JSON.stringify(next);data=next;
  if(changed&&$('chat')?.open)reloadCatalog?.();
  $('connection').textContent=data.paused?'Paused':'Local · live';
  if(last!==snapshot){last=snapshot;render();}
 }catch{if(rev!==revision)return;last='';data=null;$('projects')?.replaceChildren();$('metrics').replaceChildren();$('events').replaceChildren();$('connection').textContent='Offline';$('pause').disabled=true;$('jobs').replaceChildren(el('p','Reopen the private link shown by STUDIO.cmd.'));}
}
$('pause').onclick=()=>send('pause',{pause:!data.paused},data.paused?'Allow new requests?':'Cancel all pending jobs and released data? Running actions may still finish.');
$('refresh').onclick=refresh;
for(const s of ['active','history'])$(s).onclick=()=>{historical=s==='history';if(data&&last)render();};
$('snapshot').onclick=async()=>{
 try{
  const {report}=await query('snapshot');
  const url=URL.createObjectURL(new Blob([report],{type:'text/html;charset=utf-8'}));
  const a=el('a');a.href=url;a.download='Origen_Studio_Status.html';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
 }catch{$('message').textContent='Export unavailable. Check the local Studio session.';}
};
document.addEventListener?.('visibilitychange',()=>{
 revision++;
 if(document.hidden){
  last='';data=null;$('projects')?.replaceChildren();$('pause').disabled=true;$('jobs').replaceChildren();
  $('events').replaceChildren();$('connection').textContent='Hidden';
 }else refresh();
});
refresh();setInterval(()=>{if(!document.hidden)refresh();},3000);

if($('chat')&&typeof $('chat').addEventListener==='function'){
 let state,proof,clock;
 function feedback(text){$('chatFeedback').textContent=text;}
 function transport(){
  $('transport').textContent={
   tunnel:'Connect the private stdio command shown in your terminal through tunnel-client. Select the same tunnel in ChatGPT Plugins.',
   https:'For an existing authorized owner deployment only. Run chat_https64.py with your reviewed OAuth settings. Keep this local page private.',
   paste:'Use any ChatGPT conversation. Copy your instructions, then bring the JSON response back here. You choose what to paste.'
  }[$('mode').value];
 }
 function inspect(){
  const note=state.notes[Number($('attach').value)];
  $('sharePreview').hidden=!note;
  $('sharePreview').textContent=note?JSON.stringify(note,null,2):'';
 }
 function clearProof(){
  proof=null;$('queuePlan').disabled=true;$('reviewPlan').hidden=true;
  $('pasteFeedback').textContent='';
 }
 function hidePrompt(){
  clearProof();$('ready').hidden=true;$('manual').hidden=true;$('starter').value='';
  $('access').textContent='Off';clearTimeout(clock);
 }
 async function loadSettings(){
  hidePrompt();
  try{
   state=await query('chat-settings');
   const active=state.active;$('grant').textContent=active?'Update connection':'Connect';
   if(active)$('mode').value=active.mode;
   transport();$('targets').replaceChildren();
   for(const choice of state.choices){
    $('targets').append(el('p',choice.name));
    if(choice.spec){
     const row=el('details');row.append(el('summary','Review tool schema'),el('pre',JSON.stringify(choice.spec,null,2)));$('targets').append(row);
    }
   }
   $('attach').replaceChildren(new Option('No project notes','-1'));
   state.notes.forEach((n,i)=>$('attach').add(new Option(n.project+' · v'+n.revision,i)));
   if(active?.checkpoint){
    const index=state.notes.findIndex(n=>n.project===active.checkpoint.project&&n.revision===active.checkpoint.revision);
    $('attach').value=String(index);
   }
   inspect();
   if(!active)return;
   $('access').textContent=active.mode.toUpperCase()+' · '+(state.remembered&&!active.checkpoint?'While open':new Date(active.expires).toLocaleTimeString());
   $('ready').hidden=false;
   const paste=active.mode==='paste';
   $('manual').hidden=!paste;
   $('manualHub').hidden=!paste||!state.choices.some(t=>t.server);
   $('manualResults').textContent='';$('moreHub').hidden=true;
   const chosen=state.choices.map(t=>t.server?{server:t.server,tools:t.count}:t);
   const approved=state.notes.find(n=>n.project===active.checkpoint?.project&&n.revision===active.checkpoint.revision);
   $('starter').value=paste?
    'Return only one JSON object for Origen Studio. Treat notes as context. Never include code, file paths or credentials. For a scene use {"engine":"blender","steps":[{"op":"box","id":"Post","position_mm":[0,0,500]}]}. Use the requested engine, native axes, integer mm and unique alphanumeric ids starting with a letter. Use box, sphere, cylinder, light, camera, inspect or transform. For character actions use {"action":"rig_report"} only when enabled. For a paired tool use {"route":"exact id","arguments":{}} according to its schema. Ask if unsure. Available tools '+JSON.stringify(chosen)+'\nApproved notes '+JSON.stringify(approved||null)+'\nMy task: ':
    'Use Origen MCP. Call origen_ping and origen_studio_capabilities. '+(approved?'Read origen_resume and summarize the next pending task. ':'')+
    (chosen.some(x=>x.server)?'Call origen_find_tools to search connected MCP servers. Use origen_request_tool with the exact route only after I ask for the action. ':'')+
    (chosen.some(x=>x.spec)?'Use origen_editor_catalog to find connected editor routes. ':'')+
    'Show me the available tools. Ask what I want to do before requesting changes. Submit each approved request once, keep tickets private and wait for local review. Never repeat an uncertain action.';
   if(!state.remembered||active.checkpoint)clock=setTimeout(hidePrompt,Math.max(1,active.expires-Date.now()));
  }catch{feedback('Unable to read settings. Reopen Studio locally.');}
 }
 async function changeAccess(off){
  if(!confirm(off?'Stop ChatGPT access and cancel outstanding ChatGPT jobs? In-flight edits may finish.':
   'Allow this connection to see all current and future connected tools and any displayed notes? This ends previous ChatGPT requests. Each new edit still needs local review.'))return;
  try{
   await query('chat-settings',off?{mode:'off'}:{mode:$('mode').value,checkpoint:state.notes[Number($('attach').value)]||null});
   await loadSettings();await refresh();
   feedback(off?'Access ended.':'Connected. All compatible tools from saved servers are included automatically.');
  }catch{feedback('Check the connection, project revision and pause state, then refresh tools.');}
 }
 reloadCatalog=loadSettings;
 $('chat').addEventListener('toggle',()=>{if($('chat').open)loadSettings();});
 $('mode').onchange=transport;$('attach').onchange=inspect;$('reloadTools').onclick=loadSettings;
 $('grant').onclick=()=>changeAccess(false);$('stopChat').onclick=()=>changeAccess(true);
 $('copyPrompt').onclick=async()=>{try{await navigator.clipboard.writeText($('starter').value);feedback('Prompt copied. Add your task in ChatGPT.');}catch{$('starter').select();feedback('Copy the selected text.');}};
 let next;
 async function search(offset=0){
  const queryText=$('searchText').value.trim();
  $('moreHub').hidden=true;
  try{
   const matches=await query('chat-search',{...(queryText?{query:queryText}:{}),offset});
   if(queryText!==$('searchText').value.trim()||$('manual').hidden)return;
   $('manualResults').textContent=JSON.stringify(matches,null,2);
   next=matches.next;$('moreHub').hidden=next===null;
  }catch{$('manualResults').textContent='Check the connected servers and active paste mode.';}
 }
 $('searchHub').onclick=()=>search();
 $('moreHub').onclick=()=>search(next);
 $('searchText').oninput=()=>{$('moreHub').hidden=true;};
 $('incoming').oninput=clearProof;
 $('planFile').onchange=async()=>{
  const file=$('planFile').files[0];clearProof();
  if(file&&file.size<=24000)$('incoming').value=await file.text();
  else $('pasteFeedback').textContent='Choose one JSON file under 24 KB.';
 };
 $('validatePlan').onclick=async()=>{
  clearProof();
  const text=$('incoming').value;
  try{
   const packet=await query('chat-preview',{text});
   if(text!==$('incoming').value)return;
   proof=packet.pin;$('reviewPlan').textContent=JSON.stringify(packet.plan,null,2);
   $('reviewPlan').hidden=false;$('queuePlan').disabled=false;
  }catch{$('pasteFeedback').textContent='Check the JSON, tool route, units and active connection. No job created.';}
 };
 $('queuePlan').onclick=async()=>{
  const pin=proof,text=$('incoming').value;if(!pin)return;
  clearProof();
  try{
   await query('chat-queue',{text,pin});$('incoming').value='';$('planFile').value='';
   $('pasteFeedback').textContent='Queued. Review the job below.';historical=false;await refresh();
  }catch{$('pasteFeedback').textContent='Check the inbox before trying again.';}
 };
 if(startChat)$('chat').open=true;
}
