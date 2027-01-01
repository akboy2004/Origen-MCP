'use strict';
const secret=location.hash.slice(1),$=id=>document.getElementById(id);
history.replaceState(null,'','/servers');
$('studio').href='/#'+secret;
const el=(tag,text='')=>{const node=document.createElement(tag);node.textContent=text;return node;};
let current,busy=false,helper,revision=0;
function message(value='',error=false){
 $('message').textContent=value;$('message').className=error?'error':'';
}
async function request(op,data){
 const init={cache:'no-store',redirect:'error',credentials:'omit',headers:{Authorization:'Bearer '+secret}};
 if(data){init.method='POST';init.headers['Content-Type']='application/json';init.body=JSON.stringify(data);}
 let r;
 try{r=await fetch('/servers/'+op,init);}catch{throw Error('Connection interrupted. Check the saved servers before trying again.');}
 const json=await r.json();
 if(!r.ok)throw Error(json.error||'Open a fresh private link from Origen on this computer.');
 return json;
}
function detect(){
 const value=$('source').value.trim();
 const repo=/^https:\/\/(?:www\.)?github\.com\//i.test(value);
 $('kind').textContent=!value?'Auto-detect':repo?'GitHub':/^https?:\/\//i.test(value)?'HTTP':value.startsWith('{')?'JSON':'Local program';
 $('alias').disabled=busy||repo;
 $('alias').placeholder=repo?'Set from repository':'Name automatically';
 $('preview').disabled=busy||!value;
}
function lock(on){
 busy=on;
 for(const id of ['source','back','confirm','refresh','another'])$(id).disabled=on;
 document.querySelectorAll('.remove').forEach(b=>b.disabled=on);
 detect();
}
function go(part){
 for(const id of ['edit','review','done'])$(id).hidden=id!==part;
 message();
}
function button(text,action,cls='small'){
 const b=el('button',text);b.className=cls;b.onclick=action;return b;
}
function showServer({server,count,id}){
 const item=el('div');item.className='item';
 const row=el('div');row.className='row';
 const title=el('div');title.append(el('strong',server),el('span',count+(count===1?' tool':' tools')));
 const search=el('div');search.className='tools';search.hidden=true;
 const query=el('input');query.type='search';query.placeholder='Find a tool';query.maxLength=120;query.setAttribute('aria-label','Find a tool on '+server);
 const results=el('ul');
 let seq=0,next=null;
 async function load(offset){
  const version=++seq;more.hidden=true;
  try{
   const page=await request('search',{server,query:query.value.trim(),offset});
   if(seq!==version)return;
   if(!offset)results.replaceChildren();
   results.append(...page.tools.map(t=>el('li',t)));
   if(!page.total)results.append(el('li','No matching tools'));
   next=page.next;more.hidden=next===null;
  }catch(e){message(e.message,true);}
 }
 const more=button('Show more',()=>load(next));
 query.oninput=()=>load(0);
 search.append(query,results,more);
 const toggle=button('View tools',()=>{
  search.hidden=!search.hidden;toggle.textContent=search.hidden?'View tools':'Hide tools';
  if(!search.hidden){load(0);query.focus();}
 });
 const remove=button('Disconnect',async()=>{
  if(busy||!confirm('Disconnect '+server+' and cancel its waiting requests? This keeps installed files. An action already sent may finish.'))return;
  lock(true);
  try{
   await request('remove',{server,id});current=null;go('edit');await refresh();
   message(server+' disconnected.');
  }catch(e){message(e.message,true);}finally{lock(false);}
 },'small remove');
 remove.disabled=busy;
 row.append(title,toggle,remove);item.append(row,search);return item;
}
async function refresh(){
 const version=++revision;
 const page=await request('list');
 if(version!==revision)return;
 helper=page.helper;
 const rows=page.servers;
 $('totals').textContent=rows.length+' saved  ·  '+rows.reduce((sum,x)=>sum+x.count,0)+' tools';
 $('list').replaceChildren(...rows.map(showServer));
 $('empty').hidden=rows.length!==0;
}
$('refresh').onclick=()=>refresh().catch(e=>message(e.message,true));
$('source').oninput=detect;
$('preview').onclick=async()=>{
 if(busy)return;
 lock(true);message('Checking the source…');
 try{
  current=await request('preview',{text:$('source').value,name:$('alias').value});
  const d=current.details;
  $('details').replaceChildren();
  for(const [key,value] of Object.entries(d)){
   if(key==='engine'||key==='tool')continue;
   const title=({id:'Server name',alias:'Server name',url:'MCP endpoint',command:'Program',args:'Arguments',cwd:'Working folder',format:'Package type',transport:'Connection type'})[key]||key;
   $('details').append(el('dt',title),el('dd',Array.isArray(value)?JSON.stringify(value):String(value)));
  }
  $('caution').textContent=(d.repository||current.runner?'Connecting can download and run third-party code with your permissions. Verify the publisher and package. ':d.command?'Discovery runs this program with your permissions. Verify the executable and arguments. ':'Connecting sends discovery requests to this endpoint. ')+
   'All compatible tools become available to connected clients. Each action requires local approval.';
  $('confirm').textContent=d.repository?'Install & connect':'Connect server';
  go('review');$('review').scrollIntoView({block:'nearest'});
 }catch(e){message(e.message,true);}finally{lock(false);}
};
$('back').onclick=()=>{current=null;go('edit');$('source').focus();};
$('confirm').onclick=async()=>{
 if(!current||busy||document.hidden)return;
 const proof=current.proof;current=null;
 lock(true);message('Connecting and discovering tools… Keep Origen open.');
 try{
  const s=await request('confirm',{proof});
  $('source').value='';$('alias').value='';
  $('saved').textContent=s.server+' connected';
  $('result').textContent=s.compatible+(s.compatible===1?' tool is':' tools are')+' ready. '+(s.skipped?s.skipped+' unsupported tools skipped. ':'')+'Saved on this PC for next time.';
  $('prompt').textContent='Use Origen MCP. Call origen_find_tools for the server "'+s.server+'". Show me what it can do and wait for my task.';
  $('continue').href=helper||$('studio').href;
  $('continue').textContent=helper?'Continue in chat →':'Open Studio →';
  go('done');$('done').scrollIntoView({block:'nearest'});
 }catch(e){go('edit');message(e.message,true);}finally{
  lock(false);await refresh().catch(e=>message(e.message,true));
 }
};
$('copy').onclick=async()=>{
 try{await navigator.clipboard.writeText($('prompt').textContent);$('copy').textContent='Copied';}
 catch{message('Select and copy the prompt above.');}
};
$('another').onclick=()=>{$('copy').textContent='Copy prompt';go('edit');$('source').focus();};
detect();$('refresh').onclick();
