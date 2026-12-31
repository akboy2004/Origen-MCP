import {resourceSnapshot} from './resource-budget.mjs';
import {performance} from 'node:perf_hooks';
export class Metrics {
 constructor(){this.started=Date.now();this.data=new Map();}
 record(id,kind,ok,elapsed){const key=id+'/'+kind;let m=this.data.get(key);if(!m){m={id,kind,count:0,failures:0,totalMs:0,maxMs:0,samples:[]};this.data.set(key,m);}m.count++;m.failures+=ok?0:1;m.totalMs+=elapsed;m.maxMs=Math.max(m.maxMs,elapsed);m.samples.push(elapsed);if(m.samples.length>128)m.samples.shift();}
 start(id,kind){const t=performance.now();let done=false;return ok=>{if(done)return;done=true;this.record(id,kind,ok,performance.now()-t);};}
 snapshot(){const r=n=>Math.round(n*100)/100;return {uptimeMs:Math.max(0,Date.now()-this.started),memoryBytes:process.memoryUsage().rss,resources:resourceSnapshot(),operations:[...this.data.values()].map(({samples,totalMs,...m})=>({...m,maxMs:r(m.maxMs),averageMs:r(totalMs/m.count),recentP95Ms:r([...samples].sort((a,b)=>a-b)[Math.ceil(samples.length*.95)-1]??0)}))};}
}
export function filterLogs(logs,{server,status,limit=200}={}){if(!Number.isInteger(limit)||limit<1||limit>200)throw Error('Invalid log limit');return logs.filter(l=>(!server||l.server===server)&&(!status||l.status===status)).slice(0,limit);}
