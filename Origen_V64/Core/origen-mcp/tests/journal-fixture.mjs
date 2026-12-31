import readline from 'node:readline';
import {reply,tool} from './passthrough-fixture.mjs';
for await(const line of readline.createInterface({input:process.stdin})){const m=JSON.parse(line);if(m.method==='tools/call'&&m.params.arguments.code==='crash')process.exit(12);if(m.method==='tools/call'&&m.params.arguments.code==='hang'){if(m.params._meta?.progressToken)console.log(JSON.stringify({jsonrpc:'2.0',method:'notifications/progress',params:{progressToken:m.params._meta.progressToken,progress:1,total:2}}));continue;}reply(m,x=>console.log(JSON.stringify(x)),[tool]);}
