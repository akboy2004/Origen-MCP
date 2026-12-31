import readline from 'node:readline';
import {respond} from './protocol20-fixture.mjs';
const r=readline.createInterface({input:process.stdin});
r.on('line',line=>{const m=JSON.parse(line);if(m.id===undefined)return;let response;
 if(m.method==='completion/complete')response={jsonrpc:'2.0',id:m.id,result:{completion:{values:['भारत','Mumbai'],total:2,hasMore:false},_meta:{original:m.params}}};
 else{response=respond(m);if(m.method==='initialize')response.result.capabilities.completions={};}process.stdout.write(JSON.stringify(response)+'\n');});
