// Local terminal only. All additions go through the same preview and one-use approval as Studio.
import {createInterface} from 'node:readline';
import {manager} from './add-server64.mjs';
import {githubReviews} from './github-review64.mjs';
import {searchHub} from './hub64.mjs';

const clean=value=>String(value).replace(/[\p{C}\p{Zl}\p{Zp}]/gu,'?');
const count=(n,noun)=>n+' '+noun+(n===1?'':'s');
const commands=['/mcp','/add','/tools','/remove','/help','/quit'];
const tint=(n,s)=>process.stdout.hasColors?.()&&!process.env.NO_COLOR?'\x1b['+n+'m'+s+'\x1b[0m':s;
const accent=s=>tint(36,s);
const field=(label,value)=>console.log('  '+label.padEnd(14)+clean(value));

function list(rows){
 console.log('\n  '+tint(1,'Saved servers')+'   '+count(rows.length,'server')+'  /  '+count(rows.reduce((n,r)=>n+r.count,0),'tool'));
 const width=Math.max(14,...rows.map(r=>r.server.length+3));
 for(const row of rows)console.log('  '+clean(row.server).padEnd(width)+count(row.count,'tool'));
}

function help(){
 console.log('\n  Paste a setup directly or use one of these commands.\n');
 field('/mcp','Show saved servers and compatible tool counts');
 field('/add','Paste a URL, GitHub repository, stdio command or JSON');
 field('/tools','Search all tools, for example /tools render');
 field('/remove','Disconnect a saved server, for example /remove design');
 field('/quit','Close the console. Saved connections stay on this PC.');
 console.log('\n  To set a name, use /mcp add design --url https://example.invalid/mcp');
 console.log('  or /mcp add design -- node "C:/My Tools/server.mjs"');
 console.log('  Use HUB_ environment variable names for credentials.');
}

function review({details:d,runner}){
 console.log('\n  '+tint(1,'Review connection'));
 const labels={id:'Server',alias:'Server',url:'Endpoint',transport:'Transport',args:'Arguments',command:'Program',
  cwd:'Folder',repository:'Repository',format:'Package type',name:'Package',version:'Version',commit:'Commit',
  sha256:'SHA-256',entry:'Entry point',integrity:'Integrity',tokenEnv:'Bearer env',apiKeyEnv:'API key env',
  envAllow:'Environment',protocolEra:'Protocol'};
 for(const [key,label] of Object.entries(labels)){
  if(!Object.hasOwn(d,key))continue;
  let value=d[key];
  if(key==='transport')value=value==='http'?'Streamable HTTP':'stdio';
  if(Array.isArray(value))value=value.map(x=>JSON.stringify(x)).join(' ')||'(none)';
  field(label,value);
 }
 console.log('\n  '+(d.repository||runner?'This can download and run third-party code on your PC.':
  d.command?'Discovery runs this program with your permissions.':'Discovery contacts this MCP endpoint.'));
 console.log('  Verify the source. Clients can access all compatible tools.');
}

async function add(servers,ask,text,name){
 if(!text)return;
 const repo=/^https:\/\/(?:www\.)?github\.com\//i.test(text);
 if(repo)console.log('  Checking public repository and release metadata...');
 const plan=await servers.request('preview',{text,name});
 if(plan.error){
  const msg=plan.error.includes('optional name field')?'Name already in use. Use /mcp add NAME -- COMMAND or /mcp add NAME --url URL.':plan.error;
  console.log('  '+clean(msg));return;
 }
 review(plan);
 if(await ask('  Type CONNECT to approve or press Enter to cancel > ')!=='CONNECT'){
  console.log('  Cancelled. No server added.');return;
 }
 console.log('  '+(repo?'Installing the reviewed package and discovering tools...':'Discovering tools...'));
 const result=await servers.request('confirm',{proof:plan.proof});
 if(result.error){console.log('  '+clean(result.error));return;}
 console.log('\n  '+tint(32,'Saved.')+' '+clean(result.server)+' has '+count(result.compatible,'compatible tool')+'. Skipped: '+result.skipped+'.');
 console.log('  Your AI client can find the tools with origen_find_tools.');
}

async function manual(servers,ask){
 const name=await ask('  Short unique server alias > ');
 if(!name)return;
 let text=await ask('  MCP URL, absolute executable, or one server JSON object > ',true);
 if(!text)return;
 if(!text.startsWith('{')&&!/^https?:/i.test(text)){
  const input=await ask('  Arguments as a JSON array, e.g. [] > ');
  let args;
  try{args=JSON.parse(input||'[]');}catch{console.log('  Use a JSON array of arguments.');return;}
  text=JSON.stringify({command:text,args});
 }
 await add(servers,ask,text,name);
}

async function tools(q,ask,query){
 if(query.length>120){console.log('  Use up to 120 characters.');return;}
 let offset=0;
 do{
  const page=searchHub(q,{query,offset});
  if(!offset)console.log('\n  '+count(page.total,'matching tool'));
  for(const t of page.tools)console.log('  '+accent(clean(t.server))+'  /  '+clean(t.tool));
  if(page.next===null||page.next<=offset||!/^y$/i.test(await ask('  Show more? [y/N] > ')))return;
  offset=page.next;
 }while(true);
}

async function remove(servers,ask,name){
 if(!name){list(servers.list());name=await ask('  Server alias > ');}
 if(!name)return;
 const row=servers.list().find(r=>r.server===name);
 if(!row){console.log('  Server not found. Use /mcp for the saved names.');return;}
 console.log('  Disconnect '+clean(name)+' and cancel waiting requests? Installed files stay on disk.');
 if(await ask('  Type REMOVE to disconnect or press Enter to cancel > ')!=='REMOVE'){
  console.log('  Cancelled. Server retained.');return;
 }
 const result=await servers.request('remove',{server:name,id:row.id});
 console.log('  '+clean(result.error||('Disconnected '+name+'.')));
}

// An approval always requires a fresh answer after the review is printed.
// Consume multi-line JSON only during setup. Never queue extra pasted lines as approvals.
function terminal(){
 if(!process.stdin.isTTY)throw Error('Open Origen in a local terminal.');
 const ui=createInterface({input:process.stdin,output:process.stdout,historySize:0,
  completer:line=>[commands.filter(x=>x.startsWith(line)),line]});
 let waiting,closed=false;
 const finish=value=>{const current=waiting;waiting=null;current?.resolve(value);};
 ui.on('SIGINT',()=>ui.close());
 ui.on('close',()=>{closed=true;finish('');});
 ui.on('line',line=>{
  if(!waiting)return;
  const entry=waiting;
  const text=(entry.partial+line).trim();
  if(entry.json&&text.length<=16000&&text.startsWith('{')&&line.trim()&&incomplete(text)){
   entry.partial=text+'\n';ui.setPrompt('  ... ');ui.prompt();return;
  }
  finish(text);
 });
 return {
  ask(prompt,json=false){
   if(closed)return Promise.resolve('');
   if(ui.line){ui.write(null,{ctrl:true,name:'e'});ui.write(null,{ctrl:true,name:'u'});}
   return new Promise(resolve=>{
    waiting={resolve,json,partial:''};ui.setPrompt(prompt);ui.prompt();
   });
  },
  close:()=>ui.close()
 };
}
function incomplete(text){
 let quoted=false,depth=0;
 for(let i=0;i<text.length;i++){
  const c=text[i];
  if(quoted&&c==='\\'){i++;continue;}
  if(c==='"')quoted=!quoted;
  else if(!quoted&&c==='{')depth++;
  else if(!quoted&&c==='}')depth--;
 }
 return depth>0;
}

export async function connections(q,{once=false,io=terminal()}={}){
 const {ask}=io;
 const github=githubReviews(q),servers=manager(q,github);
 try{
  console.log('\n  '+tint(1,'Origen MCP')+'   /   Connections   /   V64');
  console.log('  '+ '-'.repeat(Math.min(62,Math.max(24,(process.stdout.columns||80)-5))));
  const rows=servers.list();
  if(rows.length)list(rows);
  console.log('\n  Paste an MCP URL, GitHub link, trusted command or server JSON.');
  console.log('  Keep passwords, API keys and private tokens out of this console.\n');
  console.log(once?'  A add manually   L list tools   R remove   Enter exits':'  /mcp  Servers    /tools  Search    /remove  Disconnect    /help    /quit');
  do{
   let input=await ask(accent('\n  origen > '),true);
   if(!input||/^\/(?:quit|exit)$/i.test(input))break;
   if(/^\/mcp\s+/i.test(input))input='/'+input.slice(5).trimStart();
   const match=/^\/([a-z]+)(?:\s+(.*))?$/is.exec(input);
   const cmd=match?.[1].toLowerCase(),arg=match?.[2]||'';
   if(cmd==='help')help();
   else if(cmd==='mcp'||cmd==='list')list(servers.list());
   else if(cmd==='tools'||/^l$/i.test(input))await tools(q,ask,cmd?arg:await ask('  Search all paired tools > '));
   else if(cmd==='remove'||/^r$/i.test(input))await remove(servers,ask,arg);
   else if(/^a$/i.test(input))await manual(servers,ask);
   else if(cmd==='add'){
    const named=/^([\w-]+)\s+(--url|--)\s+(.+)$/s.exec(arg);
    if(named)await add(servers,ask,named[3],named[1]);
    else await add(servers,ask,arg||await ask('  Paste setup > ',true));
   }else if(cmd)console.log('  Unknown command. Use /help to see the available commands.');
   else await add(servers,ask,input);
   if(!once)console.log('  Paste another setup, use /mcp or press Enter to exit.');
  }while(!once);
 }finally{servers.close();github.close();io.close();}
}
