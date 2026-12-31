// Ephemeral calculator service used only by tests/chatgpt.py.
import {createInterface} from 'node:readline';
const tools=Array.from({length:1000},(_,i)=>({name:'convert_'+i,
 description:'Convert by a constant scale factor',inputSchema:{type:'object',properties:{amount:{type:'number'}},required:['amount'],additionalProperties:false}}));
for await(const line of createInterface({input:process.stdin})){
 const {id,method,params}=JSON.parse(line);
 if(id===undefined)continue;
 let result;
 if(method==='initialize')result={protocolVersion:params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'units',version:'1'}};
 else if(method==='tools/list'){
  const offset=Number(params.cursor||0),end=offset+200;
  result={tools:tools.slice(offset,end),...(end<tools.length?{nextCursor:String(end)}:{})};
 }else if(method==='tools/call')result={content:[{type:'text',text:String(params.arguments.amount*Number(params.name.slice(8)))}]};
 else result={};
 console.log(JSON.stringify({jsonrpc:'2.0',id,result}));
}
