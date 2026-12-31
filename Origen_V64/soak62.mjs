// Bounded local stability check with synthetic servers only, not a 24-hour soak claim.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {performance} from 'node:perf_hooks';
import {Gateway} from './Core/origen-mcp/src/gateway.mjs';
import {hash} from './Core/origen-mcp/src/policy.mjs';
const count=Number(process.argv[2]??500);if(!Number.isSafeInteger(count)||count<1||count>5000)throw Error('Choose 1–5000 rounds');
const fixture=fileURLToPath(new URL('./Core/origen-mcp/tests/fixture.mjs',import.meta.url));
const schema={type:'object',properties:{value:{type:'string',maxLength:100}},required:['value'],additionalProperties:false};
const pin=hash({name:'echo',description:'Echo a synthetic value.',inputSchema:schema,annotations:null});
const servers=['alpha','beta'].map(id=>({id,enabled:true,transport:'stdio',command:process.execPath,args:[fixture,id],tools:{echo:'read'},pins:{echo:pin}}));
const g=new Gateway({servers});const start=performance.now();let calls=0,reconnects=0;const rssStart=process.memoryUsage().rss;let rssPeak=rssStart;try{
 const tools=await g.list();const names=servers.map(s=>tools.find(t=>t.name.startsWith(s.id+'__echo_')).name);
 for(let i=0;i<count;i++){
  if(i&&i%100===0){g.servers.get('alpha').conn.close('Synthetic reconnect check');await g.list();reconnects++;}
  const results=await Promise.all(names.map((name,j)=>g.call(name,{value:`round-${i}-${j}`})));
  for(const [j,r] of results.entries()){assert.equal(r.isError,undefined);const data=JSON.parse(r.content[0].text);assert.equal(data.label,servers[j].id);assert.equal(data.value,`round-${i}-${j}`);assert.equal(data.writes,0);calls++;}
  await new Promise(resolve=>setTimeout(resolve,70)); rssPeak=Math.max(rssPeak,process.memoryUsage().rss);
 }
 assert.equal(g.approvals.pending.size,0);assert.ok([...g.servers.values()].every(s=>!s.busy&&s.conn.pending.size===0));
 console.log(JSON.stringify({passed:true,rounds:count,calls,reconnects,elapsedMs:Math.round(performance.now()-start),rssStartMiB:Math.round(rssStart/1048576*10)/10,rssPeakMiB:Math.round(rssPeak/1048576*10)/10,syntheticOnly:true,hostVerified:false},null,2));
}finally{g.close();}
