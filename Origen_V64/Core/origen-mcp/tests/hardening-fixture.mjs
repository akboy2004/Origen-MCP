import readline from 'node:readline';
const kind=process.argv[2];
for await(const line of readline.createInterface({input:process.stdin})){
 const m=JSON.parse(line);if(m.id===undefined)continue;
 let result={};if(m.method==='initialize')result={protocolVersion:m.params.protocolVersion,capabilities:{tools:{}}};
 if(m.method==='tools/list'&&kind==='catalog'){
  const page=Number(m.params.cursor??0);
  result={tools:Array.from({length:10},(_,i)=>({name:`t${page}-${i}`,description:'a'.repeat(120000),inputSchema:{type:'object'}})),...(page===0?{nextCursor:'1'}:{})};
 }
 const response={jsonrpc:'2.0',id:m.id,result};
 if(kind==='both'){response.error={code:-32000,message:'synthetic'};}
 if(kind==='missing'){delete response.result;}
 if(kind==='utf8'){process.stdout.write(Buffer.concat([Buffer.from('{"jsonrpc":"2.0","id":'+m.id+',"result":"'),Buffer.from([0xff]),Buffer.from('"}\n')]));continue;}
 console.log(JSON.stringify(response));
}
