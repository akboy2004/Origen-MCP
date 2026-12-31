// Bounded expansion of acyclic local JSON Pointer references and conditional schemas.
// Never fetches remote schemas. Unsupported vocabularies still fail closed in policy.mjs.
import {plain} from './config.mjs';
export function expandSchema(root){
 let nodes=0;
 const resolve=ref=>{if(typeof ref!=='string'||!ref.startsWith('#/$defs/')||ref.includes('%'))throw Error('Only local $defs references supported');let v=root;for(const raw of ref.slice(2).split('/')){if(/~(?![01])/.test(raw))throw Error('Invalid pointer');const k=raw.replace(/~1/g,'/').replace(/~0/g,'~');if(!plain(v)||!Object.hasOwn(v,k)||['__proto__','constructor','prototype'].includes(k))throw Error('Unresolved schema pointer');v=v[k];}return v;};
 function visit(s,stack=[],depth=0){if(++nodes>10000||depth>32)throw Error('Schema expansion budget exceeded');if(typeof s==='boolean')return s;if(!plain(s))throw Error('Invalid schema');const o={};const branches=[];
  if(s.$schema!==undefined&&!['https://json-schema.org/draft/2020-12/schema','https://json-schema.org/draft/2020-12/schema#'].includes(s.$schema))throw Error('Unsupported schema dialect');
  if(s.$id!==undefined&&(stack.length||depth>0||Object.hasOwn(s,'$ref')||Object.hasOwn(s,'$defs')))throw Error('Schema base URI changes unsupported');
  if(Object.hasOwn(s,'$defs')){if(depth!==0||!plain(s.$defs))throw Error('Only root $defs supported');for(const key of Object.keys(s.$defs)){if(['__proto__','constructor','prototype'].includes(key))throw Error('Unsafe definition');}}
  if(Object.hasOwn(s,'$ref')){const ref=s.$ref;if(stack.includes(ref))throw Error('Recursive reference unsupported');branches.push(visit(resolve(ref),[...stack,ref],depth+1));}
  if(Object.hasOwn(s,'if')){const test=visit(s.if,stack,depth+1);const yes=Object.hasOwn(s,'then')?visit(s.then,stack,depth+1):true;const no=Object.hasOwn(s,'else')?visit(s.else,stack,depth+1):true;branches.push({anyOf:[{allOf:[test,yes]},{allOf:[{not:test},no]}]});}else if(Object.hasOwn(s,'then')||Object.hasOwn(s,'else'))throw Error('Conditional without if');
  for(const [k,v] of Object.entries(s)){if(['$defs','$ref','if','then','else'].includes(k))continue;if(k==='format'){if(typeof v!=='string')throw Error('Invalid format annotation');continue;}if(['properties','dependentSchemas'].includes(k)){if(!plain(v))throw Error('Invalid properties');o[k]=Object.fromEntries(Object.entries(v).map(([p,x])=>[p,visit(x,stack,depth+1)]));}else if(['items','additionalProperties','not','contains','propertyNames','unevaluatedProperties','unevaluatedItems'].includes(k))o[k]=visit(v,stack,depth+1);else if(['allOf','anyOf','oneOf','prefixItems'].includes(k)){if(!Array.isArray(v)||v.length>16)throw Error('Invalid composition');o[k]=v.map(x=>visit(x,stack,depth+1));}else Object.defineProperty(o,k,{value:v,enumerable:true,writable:true,configurable:true});}
  if(branches.length)o.allOf=[...(o.allOf??[]),...branches];return o;
 }
 return visit(root);
}
