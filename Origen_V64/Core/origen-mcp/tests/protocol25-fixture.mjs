import readline from 'node:readline';
const send=m=>console.log(JSON.stringify({jsonrpc:'2.0',...m}));
let caps={},n=0;const waiting=new Map();
for await(const line of readline.createInterface({input:process.stdin})){
 const m=JSON.parse(line);
 if(!m.method&&waiting.has(m.id)){const orig=waiting.get(m.id);waiting.delete(m.id);send({id:orig,result:{contents:[{uri:'unity://state',text:'भारत\r\n'}],_meta:{caps,reply:m.result??m.error}}});continue;}
 if(m.id===undefined)continue;
 if(m.method==='initialize'){caps=m.params.capabilities;send({id:m.id,result:{protocolVersion:m.params.protocolVersion,capabilities:{resources:{}},serverInfo:{name:'callback-test',version:'1'}}});}
 else if(m.method==='resources/read'){const id='callback-'+(++n);waiting.set(id,m.id);const mode=process.argv[2]??'sampling';send({id,method:mode==='sampling'?'sampling/createMessage':'elicitation/create',params:mode==='sampling'?{messages:[{role:'user',content:{type:'text',text:'Unity भारत\r\n'}}],maxTokens:25}:{message:'Select a name',requestedSchema:{type:'object',properties:{name:{type:'string'}},required:['name']},...(mode==='url'?{mode:'url',url:'https://example.org'}:{})}});}
 else send({id:m.id,result:{resources:[{uri:'unity://state',name:'state'}]}});
}
