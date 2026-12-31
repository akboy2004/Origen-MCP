import {expandSchema} from './schema-compat.mjs';
import {createHash,randomBytes} from 'node:crypto';
import {plain} from './config.mjs';
export const canonical=x=>JSON.stringify(x,(_,v)=>plain(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
export const hash=x=>createHash('sha256').update(canonical(x)).digest('hex');
const unsupported=new Set(['$ref','$dynamicRef','$recursiveRef','if','then','else','patternProperties','dependencies','pattern','format','contentSchema']);
const supported=new Set(['$schema','$id','$comment','title','description','default','examples','deprecated','readOnly','writeOnly','type','enum','const','properties','required','additionalProperties','items','minLength','maxLength','minimum','maximum','exclusiveMinimum','exclusiveMaximum','minItems','maxItems','uniqueItems','minProperties','maxProperties','multipleOf','allOf','anyOf','oneOf','not','prefixItems','contains','minContains','maxContains','propertyNames','dependentRequired','dependentSchemas','unevaluatedProperties','unevaluatedItems']);
export function checkArguments(value){let nodes=0;function visit(v,depth){if(++nodes>20000||depth>32)throw Error('Argument complexity limit');if(typeof v==='number'&&(!Number.isFinite(v)||Number.isInteger(v)&&!Number.isSafeInteger(v)))throw Error('Non-finite input');if(v&&typeof v==='object')for(const [k,x] of Object.entries(v)){if(['__proto__','constructor','prototype'].includes(k))throw Error('Unsafe property');visit(x,depth+1);}}visit(value,0);}
function decimal(n){const [m,e='0']=String(n).toLowerCase().split('e');const [a,b='']=m.split('.');return [BigInt(a+b),Number(e)-b.length];}
function isMultiple(n,d){const [a,ae]=decimal(n),[b,be]=decimal(d);const shift=ae-be;return shift>=0?(a*10n**BigInt(shift))%b===0n:a%(b*10n**BigInt(-shift))===0n;}
class SchemaMismatch extends Error {}
export function checkSchema(s,v){
 checkArguments(v);s=expandSchema(s);validateSchema(s);
 let budget=20000;
 function evaluate(s,v,depth=0){
 if(--budget<0)throw Error('Schema evaluation budget exceeded');
 if(depth>32)throw Error('Schema nesting limit');if(s===true)return new Set();if(s===false)throw new SchemaMismatch('Schema rejects input');if(!plain(s))throw Error('Unsupported input schema');
 for(const k of Object.keys(s))if(unsupported.has(k)||!supported.has(k))throw Error(`Unsupported schema keyword: ${k}`);
 const type=t=>({object:plain(v),array:Array.isArray(v),string:typeof v==='string',boolean:typeof v==='boolean',number:typeof v==='number'&&Number.isFinite(v),integer:Number.isInteger(v),null:v===null})[t]===true;
 const evaluated=new Set();
 const merge=set=>{for(const key of set)evaluated.add(key);};
 const attempt=(branch,value=v)=>{try{return evaluate(branch,value,depth+1);}catch(e){if(e instanceof SchemaMismatch)return null;throw e;}};
 if(s.allOf)for(const branch of s.allOf)merge(evaluate(branch,v,depth+1));
 if(s.anyOf){let matched=false;for(const branch of s.anyOf){const r=attempt(branch);if(r!==null){matched=true;merge(r);}}if(!matched)throw new SchemaMismatch('No anyOf branch matched');}
 if(s.oneOf){const matched=s.oneOf.map(b=>attempt(b)).filter(r=>r!==null);if(matched.length!==1)throw new SchemaMismatch('Exactly one oneOf branch must match');merge(matched[0]);}
 if(s.not!==undefined&&attempt(s.not)!==null)throw new SchemaMismatch('Excluded by not');
 if(s.type!==undefined&&!(Array.isArray(s.type)?s.type:[s.type]).some(type))throw new SchemaMismatch('Input type mismatch');
 if(s.enum&&!s.enum.some(x=>canonical(x)===canonical(v)))throw new SchemaMismatch('Input is outside enum');if(Object.hasOwn(s,'const')&&canonical(s.const)!==canonical(v))throw new SchemaMismatch('Input differs from const');
 const bound=(n,min,max)=>{if(min!==undefined&&n<min||max!==undefined&&n>max)throw new SchemaMismatch('Input outside allowed range');};
 if(typeof v==='string')bound([...v].length,s.minLength,s.maxLength);
 if(typeof v==='number'){bound(v,s.minimum,s.maximum);if(s.exclusiveMinimum!==undefined&&v<=s.exclusiveMinimum||s.exclusiveMaximum!==undefined&&v>=s.exclusiveMaximum)throw new SchemaMismatch('Input outside exclusive range');if(s.multipleOf!==undefined&&!isMultiple(v,s.multipleOf))throw new SchemaMismatch('Input not a multiple');}
 if(Array.isArray(v)){
  bound(v.length,s.minItems,s.maxItems);
  if(s.uniqueItems&&new Set(v.map(canonical)).size!==v.length)throw new SchemaMismatch('Duplicate array elements');
  if(s.prefixItems)for(let i=0;i<Math.min(v.length,s.prefixItems.length);i++){evaluate(s.prefixItems[i],v[i],depth+1);evaluated.add(i);}
  if(s.items!==undefined)for(let i=s.prefixItems?.length??0;i<v.length;i++){evaluate(s.items,v[i],depth+1);evaluated.add(i);}
  if(s.contains!==undefined){let count=0;for(let i=0;i<v.length;i++)if(attempt(s.contains,v[i])!==null){count++;evaluated.add(i);}bound(count,s.minContains??1,s.maxContains);}
  if(s.unevaluatedItems!==undefined)for(let i=0;i<v.length;i++)if(!evaluated.has(i)){evaluate(s.unevaluatedItems,v[i],depth+1);evaluated.add(i);}
 }
 if(plain(v)){
  bound(Object.keys(v).length,s.minProperties,s.maxProperties);
  for(const k of s.required||[])if(!Object.hasOwn(v,k))throw new SchemaMismatch('Required property missing');
  for(const [key,required] of Object.entries(s.dependentRequired??{}))if(Object.hasOwn(v,key))for(const dep of required)if(!Object.hasOwn(v,dep))throw new SchemaMismatch('Dependent property missing');
  for(const [key,branch] of Object.entries(s.dependentSchemas??{}))if(Object.hasOwn(v,key))merge(evaluate(branch,v,depth+1));
  for(const [k,x] of Object.entries(v)){
   if(s.propertyNames!==undefined)evaluate(s.propertyNames,k,depth+1);
   if(['__proto__','prototype','constructor'].includes(k))throw Error('Unsafe property');
   if(s.properties&&Object.hasOwn(s.properties,k)){evaluate(s.properties[k],x,depth+1);evaluated.add(k);}
   else if(s.additionalProperties!==undefined){evaluate(s.additionalProperties,x,depth+1);evaluated.add(k);}
  }
  if(s.unevaluatedProperties!==undefined)for(const [k,x] of Object.entries(v))if(!evaluated.has(k)){evaluate(s.unevaluatedProperties,x,depth+1);evaluated.add(k);}
 }
 return evaluated;
}
 evaluate(s,v);
}
export class Approvals {
 constructor(timeout=45000){this.pending=new Map();this.timeout=timeout;this.closed=false;}
 request(tool,args,digest,signal){if(this.closed||signal?.aborted)return Promise.resolve(false);if(this.pending.size>=20)throw Error('Approval queue full');const id=randomBytes(16).toString('hex');return new Promise(resolve=>{const abort=()=>this.decide(id,false);const timer=setTimeout(abort,this.timeout);this.pending.set(id,{id,tool,args:structuredClone(args),digest,expires:Date.now()+this.timeout,resolve,timer,signal,abort});signal?.addEventListener('abort',abort,{once:true});if(signal?.aborted)abort();});}
 list(){return [...this.pending.values()].map(({id,tool,args,digest,expires})=>({id,tool,args,digest,expires}));}
 decide(id,yes){const p=this.pending.get(id);if(!p)return false;this.pending.delete(id);clearTimeout(p.timer);p.signal?.removeEventListener('abort',p.abort);p.resolve(yes===true&&Date.now()<p.expires);return true;}
 close(){this.closed=true;for(const id of this.pending.keys())this.decide(id,false);}
}

// Validate the supported subset before exposing a tool; unsupported schemas remain quarantined.
export function validateSchema(s,depth=0,state={nodes:0}){
 if(++state.nodes>10000)throw Error('Schema node budget exceeded');
 if(depth>32)throw Error('Schema nesting limit');if(typeof s==='boolean')return;if(!plain(s))throw Error('Invalid schema');
 for(const k of Object.keys(s))if(!supported.has(k))throw Error('Unsupported schema keyword: '+k);
 const types=['object','array','string','boolean','number','integer','null'];if(s.type!==undefined){const t=Array.isArray(s.type)?s.type:[s.type];if(!t.length||new Set(t).size!==t.length||t.some(x=>!types.includes(x)))throw Error('Invalid schema type');}
 if(s.required!==undefined&&(!Array.isArray(s.required)||s.required.some(x=>typeof x!=='string')||new Set(s.required).size!==s.required.length))throw Error('Invalid required list');
 if(s.enum!==undefined&&(!Array.isArray(s.enum)||!s.enum.length))throw Error('Invalid enum');
 for(const k of ['minLength','maxLength','minItems','maxItems','minProperties','maxProperties','minContains','maxContains'])if(s[k]!==undefined&&(!Number.isSafeInteger(s[k])||s[k]<0))throw Error('Invalid schema bound');
 for(const k of ['minimum','maximum','exclusiveMinimum','exclusiveMaximum','multipleOf'])if(s[k]!==undefined&&(!Number.isFinite(s[k])||k==='multipleOf'&&s[k]<=0))throw Error('Invalid numeric bound');
 for(const [a,b] of [['minLength','maxLength'],['minItems','maxItems'],['minProperties','maxProperties'],['minimum','maximum']])if(s[a]!==undefined&&s[b]!==undefined&&s[a]>s[b])throw Error('Inverted schema bounds');
 if(s.uniqueItems!==undefined&&typeof s.uniqueItems!=='boolean')throw Error('Invalid uniqueItems');
 for(const key of ['properties','dependentSchemas'])if(s[key]!==undefined){if(!plain(s[key]))throw Error('Invalid '+key);for(const [k,v] of Object.entries(s[key])){if(['__proto__','constructor','prototype'].includes(k))throw Error('Unsafe schema property');validateSchema(v,depth+1,state);}}
 if(s.dependentRequired!==undefined){if(!plain(s.dependentRequired))throw Error('Invalid dependentRequired');for(const [key,value] of Object.entries(s.dependentRequired)){if(['__proto__','constructor','prototype'].includes(key)||!Array.isArray(value)||value.some(k=>typeof k!=='string'||['__proto__','constructor','prototype'].includes(k))||new Set(value).size!==value.length)throw Error('Invalid dependentRequired entry');}}
 for(const k of ['allOf','anyOf','oneOf','prefixItems'])if(s[k]!==undefined){if(!Array.isArray(s[k])||!s[k].length||s[k].length>16)throw Error('Invalid schema composition');for(const branch of s[k])validateSchema(branch,depth+1,state);}
 if(s.not!==undefined)validateSchema(s.not,depth+1,state);
 for(const k of ['items','additionalProperties','contains','propertyNames','unevaluatedProperties','unevaluatedItems'])if(s[k]!==undefined)validateSchema(s[k],depth+1,state);
}
