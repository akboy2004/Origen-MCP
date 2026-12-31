import readline from 'node:readline';
const send=m=>console.log(JSON.stringify({jsonrpc:'2.0',...m}));
let caps={},rootId=0;const waits=new Map();
for await(const line of readline.createInterface({input:process.stdin})){
 const m=JSON.parse(line);if(!m.method&&waits.has(m.id)){const id=waits.get(m.id);waits.delete(m.id);send({id,result:{content:[{type:'text',text:JSON.stringify({caps,reply:m.result??m.error})}]}});continue;}
 if(m.id===undefined)continue;
 if(m.method==='initialize'){caps=m.params.capabilities;send({id:m.id,result:{protocolVersion:m.params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'test',version:'1'}}});}
 else if(m.method==='tools/list')send({id:m.id,result:{tools:[]}});
 else if(m.method==='tools/call'){
  const mode=m.params.arguments.mode,token=m.params._meta?.progressToken;
  if(mode==='root'){const id='root-'+(++rootId);waits.set(id,m.id);send({id,method:'roots/list'});continue;}
  let step=0;const timer=setInterval(()=>{step++;send({method:'notifications/progress',params:{progressToken:mode==='wrong'?'wrong':token,progress:mode==='repeat'?1:step,total:100,message:'original'}});if(step===7){clearInterval(timer);if(mode!=='endless')send({id:m.id,result:{content:[{type:'text',text:'भारत\r\noriginal'}],structuredContent:{done:true}}});}},140);
 }else send({id:m.id,result:{}});
}
