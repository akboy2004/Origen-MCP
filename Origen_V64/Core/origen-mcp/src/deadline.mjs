// Legacy MCP idle timeout with independent monotonic absolute cap.
import {performance} from 'node:perf_hooks';
export function requestDeadline(idleMs,maxTotalMs,expired){
 const started=performance.now(), cap=started+(maxTotalMs??idleMs);
 let timer,done=false,last=-Infinity,due=Math.min(cap,started+idleMs);
 const end=()=>{if(done)return;done=true;clearTimeout(timer);expired();};
 const arm=()=>{clearTimeout(timer);timer=setTimeout(end,Math.max(0,Math.ceil(due-performance.now())));};
 const active=()=>{if(!done&&performance.now()>=due)end();return !done;};
 arm();
 return {active,progress(p){if(!active()||maxTotalMs===undefined||!p||!Number.isFinite(p.progress)||p.progress<0||p.progress<=last||p.total!==undefined&&(!Number.isFinite(p.total)||p.total<=0||p.progress>p.total))return false;last=p.progress;due=Math.min(cap,performance.now()+idleMs);arm();return active();},stop(){done=true;clearTimeout(timer);}};
}
