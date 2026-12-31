import readline from 'node:readline';
import {reply,tool,rpcError} from './passthrough-fixture.mjs';
const mode=process.argv[2];
const tools=[tool,{...tool,name:'edit_scene',annotations:{readOnlyHint:false,destructiveHint:true}},{...tool,name:'denied_scene'}];
for await(const line of readline.createInterface({input:process.stdin})){
 const m=JSON.parse(line);const send=x=>console.log(JSON.stringify(x));
 if(m.method==='tools/list'&&mode==='error'){send({jsonrpc:'2.0',id:m.id,error:rpcError});continue;}
 if(m.method==='tools/list'&&mode==='huge-error'){send({jsonrpc:'2.0',id:m.id,error:{...rpcError,data:'x'.repeat(70000)}});continue;}
 reply(m,send,tools);
}
