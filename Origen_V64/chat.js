'use strict';
const token=location.hash.slice(1),$=k=>document.getElementById(k);
history.replaceState(null,'','/');
let state,busy=false;
function paint(s){
 state=s;
 $('studio').href=s.studio;
 $('addMcp').href=s.studio.replace('/#','/servers#');
 $('resumeTask').hidden=!s.connected;
 $('github').hidden=true;
 const api=!!s.provider;
 $('manual').open=!api;
 $('manual').querySelector('summary').hidden=!api;
 if(api){
  $('intro').textContent=s.provider+' · Each Send shares the reviewed text with the provider. Keep private details out. Approve actions in Studio.';
  document.querySelector('footer').textContent='API billing and limits are separate from chat subscriptions. Each search follow-up requires a new send. Results stay here unless you share them.';
  $('copy').className='sub';
 }
 $('summaryBox').hidden=!s.summary;
 $('summary').value=s.summary||'';
 $('billing').hidden=$('generate').hidden=!api||!(s.phase==='ask'||s.released);
 $('billing').textContent='One request to '+s.provider+'. Charges may apply.';
 $('generate').textContent=s.released?'Send edited result for summary':'Send prompt to cloud API';
 const p=s.phase;
 document.querySelectorAll('li').forEach((li,i)=>{
  li.toggleAttribute('aria-current',i===['idle','ask','waiting','result'].indexOf(p));
 });
 $('draft').hidden=p!=='idle';
 $('content').hidden=!s.text;
 $('out').value=s.text;
 $('ask').hidden=p!=='ask';
 $('wait').hidden=p!=='waiting';
 $('reset').hidden=!['ask','result'].includes(p);
 $('copyLabel').textContent=p==='result'?'Review and edit your handoff':'Review the task and tool details before sharing';
 $('out').readOnly=p!=='result';
 $('reply').value='';
 if(p==='idle')$('task').value='';
 $('status').textContent=s.notice;
 $('copy').textContent='Copy for chat';
}
async function send(op,value){
 if(busy)return;
 if(op==='generate'){
  $('status').textContent='Waiting for the provider…';
  $('out').readOnly=true;
 }
 busy=true;document.querySelectorAll('button').forEach(b=>b.disabled=true);
 try{
  const headers={Authorization:'Bearer '+token,'Content-Type':'application/json'};
  const r=await fetch(op?'/step':'/state',{method:op?'POST':'GET',headers,body:op?JSON.stringify({id:state.id,op,value}):undefined,credentials:'omit',redirect:'error',cache:'no-store'});
  if(!r.ok)throw Error();
  paint(await r.json());
 }catch{
  $('status').textContent=op==='connect'?'Include one public link in the form https://github.com/OWNER/REPO. Check Studio for any pending request.':'Check the current turn, JSON and tool route. Reopen the terminal link to refresh. Inspect Studio before repeating any action.';
 }finally{$('out').readOnly=state?.phase!=='result';busy=false;document.querySelectorAll('button').forEach(b=>b.disabled=false);}
}
$('generate').onclick=()=>{
 if(confirm('Send this text to '+state.provider+'? This uses your API quota and may cost money.'))send('generate',$('out').value);
};
$('task').oninput=()=>{$('github').hidden=!$('task').value.includes('https://github.com/');};
$('github').onclick=()=>send('connect',$('task').value);
$('resumeTask').onclick=()=>send('continue');
$('build').onclick=()=>send('task',$('task').value);
$('copy').onclick=async()=>{
 try{await navigator.clipboard.writeText($('out').value);$('copy').textContent='Copied · paste in your chat';}
 catch{$('out').select();$('copy').textContent='Copy the selected text';}
};
$('submit').onclick=()=>send('reply',$('reply').value);
$('refresh').onclick=()=>send('status');
$('cancel').onclick=()=>{if(confirm('Discard this request? This cannot undo a completed action.'))send('cancel');};
$('reset').onclick=()=>send('reset');
send();
