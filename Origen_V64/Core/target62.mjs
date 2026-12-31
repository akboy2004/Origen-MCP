// The editor must compare both opaque IDs at the point of mutation.
export const targetKey='origen/target';
export function validTarget(t){
 return t!==null && typeof t==='object' && !Array.isArray(t) &&
  Object.keys(t).length===2 && ['project','instance'].every(k=>
   Object.hasOwn(t,k) && typeof t[k]==='string' && /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$/.test(t[k]));
}
export function targetFor(tool){
 const t=tool.original?._meta?.[targetKey];
 return validTarget(t)?t:null;
}
