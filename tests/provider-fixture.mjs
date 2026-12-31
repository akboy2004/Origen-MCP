// Test-only in-process provider response. No API host is contacted.
const original=globalThis.fetch;
let iteration=0;
globalThis.fetch=async(url,init)=>{
 if(String(url).startsWith('http://127.0.0.1:'))return original(url,init);
 if(url!=='https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent'||init.headers['x-goog-api-key']!=='test-key-placeholder')throw Error('Unexpected request');
 const text=JSON.parse(init.body).contents[0].parts[0].text;
 if(text.includes('test-key-placeholder')||text.includes('http://127.0.0.1:'))throw Error('Unexpected data sent');
 const respond=answer=>Response.json({candidates:[{finishReason:'STOP',content:{parts:[{text:answer}]}}]});
 if(iteration===2&&text==='Edited for sharing. The result is 2991.')return respond('Received edited result.');
 const turn=/"turn":"([0-9a-f]+)"/.exec(text)[1];
 const tools=JSON.parse(text.split('tool page: ').at(-1)).tools;
 const request=iteration++===0?{find:'convert_997'}:{route:tools.find(t=>t.tool==='convert_997').route,arguments:{amount:3}};
 return respond(JSON.stringify({turn,request}));
};
