// Local evidence classification. Exit zero alone is not a successful verification.
export function classifyJson(result){
 if(!result||typeof result!=='object'||Array.isArray(result))return 'failed';
 if(result.status!==undefined&&!['failed','passed','skipped'].includes(result.status))return 'failed';
 if(result.status==='failed'||result.passed===false)return 'failed';
 if(result.status==='skipped')return result.passed===true?'failed':'skipped';
 if(result.passed===true||result.status==='passed')return 'passed';
 return 'failed';
}
export function classifyTap(output){
 const read=key=>{const matches=[...output.matchAll(new RegExp('^# '+key+' (\\d+)\\s*$','gm'))];return matches.length===1?Number(matches[0][1]):null;};
 const counts=Object.fromEntries(['tests','pass','fail','cancelled','skipped','todo'].map(k=>[k,read(k)]));
 const {tests,pass,fail,cancelled,skipped,todo}=counts;
 if(Object.values(counts).some(n=>!Number.isSafeInteger(n))||tests<1||pass+fail+cancelled+skipped+todo!==tests||fail||cancelled||!pass)return {status:'failed',counts};
 return {status:skipped||todo?'partial':'passed',counts};
}
