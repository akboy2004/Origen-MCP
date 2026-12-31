import {randomUUID} from 'node:crypto';
export function validProgressToken(x){return typeof x==='string'&&x.length>0&&x.length<=256||Number.isSafeInteger(x);}
// Numeric progress remains bounded. Explicit host relays may include bounded, untrusted text.
export function progressRelay(token,emit,{includeMessage=false}={}){
 if(!validProgressToken(token)||typeof emit!=='function')return undefined;
 let last=-Infinity,count=0;
 return p=>{if(!p||!Number.isFinite(p.progress)||p.progress<0||p.progress<=last||count>=100||p.total!==undefined&&(!Number.isFinite(p.total)||p.total<=0||p.progress>p.total))return;
 last=p.progress;count++;emit({progressToken:token,progress:p.progress,...(p.total===undefined?{}:{total:p.total}),...(includeMessage&&typeof p.message==='string'?{message:Buffer.byteLength(p.message)<=4096?p.message:'[Gateway: upstream progress message exceeded 4096 bytes; withheld]'}:{})});};
}
export function prepareProgress(params,options){if(!options?.onProgress)return {params};const token=randomUUID();return {params:{...params,_meta:{...params?._meta,progressToken:token}},token};}
export function cancelled(){return Error('Request cancelled after dispatch; action outcome may be unknown');}
