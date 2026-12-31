import readline from 'node:readline';
import {respond,uri,resourceResult} from './protocol20-fixture.mjs';
const send=m=>process.stdout.write(JSON.stringify(m)+'\n');
const notify=(method,params)=>send({jsonrpc:'2.0',method,...(params?{params}:{})});
const r=readline.createInterface({input:process.stdin});let subscribed=false,pending=null;
r.on('line',line=>{const m=JSON.parse(line);if(m.id==='server-ping'&&pending){const p=pending;pending=null;send({jsonrpc:'2.0',id:p,result:{...resourceResult,_meta:{pingReply:m.result}}});return;}if(m.id===undefined)return;
 if(m.method==='initialize'){const v=respond(m);v.result.capabilities.resources={subscribe:!process.argv.includes('--no-subscribe'),listChanged:true};v.result.capabilities.prompts={listChanged:true};return send(v);}
 if(['resources/subscribe','resources/unsubscribe'].includes(m.method)){subscribed=m.method==='resources/subscribe';return send({jsonrpc:'2.0',id:m.id,result:{_meta:{original:m.params}}});}
 if(m.method==='resources/read'){notify('notifications/resources/updated',{uri:'private://secret'});notify('notifications/resources/updated',{uri,...(subscribed?{_meta:{'example/context':{original:'भारत'},'private/key':'secret'}}:{})});notify('notifications/resources/list_changed');notify('notifications/prompts/list_changed');pending=m.id;return send({jsonrpc:'2.0',id:'server-ping',method:'ping'});}
 send(respond(m));
});
