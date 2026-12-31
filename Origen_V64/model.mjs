// Optional cloud API client. Only a reviewed prompt leaves the host on an explicit send.
// The browser receives the provider label and model name, never a credential.
const vendors={
 gpt:['OpenAI','OPENAI_API_KEY','https://api.openai.com/v1/responses'],
 claude:['Anthropic','ANTHROPIC_API_KEY','https://api.anthropic.com/v1/messages'],
 gemini:['Google','GEMINI_API_KEY','https://generativelanguage.googleapis.com/v1beta/models/']
};
export function cloudModel(model,env=process.env,transport=fetch){
 if(!/^(?:gpt|claude|gemini)-[a-z0-9][a-z0-9.-]{0,85}$/.test(model)||model.includes('..'))
  throw Error('Use a supported model ID starting with gpt-, claude- or gemini-. Do not paste an API key.');
 const kind=model.split('-')[0], [provider,keyName,endpoint]=vendors[kind];
 const key=env[keyName];
 if(!key||!/^\S{8,4096}$/.test(key))
  throw Error('Use your private secret manager to supply '+keyName+' to this session. Or use ORIGEN.cmd chat without an API.');
 return {
  label:provider+' / '+model,
  async generate(text,summary=false){
   if(typeof text!=='string'||!text.trim()||Buffer.byteLength(text)>60000)throw Error('Review the prompt length.');
   const headers={'Content-Type':'application/json'};
   let url=endpoint,body,extract;
   if(kind==='gpt'){
    headers.Authorization='Bearer '+key;
    body={model,input:text,store:false,max_output_tokens:3000};
    extract=data=>data.status==='completed'&&data.output.filter(m=>m.type==='message')
     .flatMap(m=>m.content).filter(c=>c.type==='output_text').map(c=>c.text).join('');
   }else if(kind==='claude'){
    headers['x-api-key']=key;headers['anthropic-version']='2023-06-01';
    body={model,messages:[{role:'user',content:text}],max_tokens:3000};
    extract=data=>data.stop_reason==='end_turn'&&data.content.filter(c=>c.type==='text').map(c=>c.text).join('');
   }else{
    headers['x-goog-api-key']=key;
    url+=model+':generateContent';
    body={contents:[{role:'user',parts:[{text}]}],generationConfig:{maxOutputTokens:3000,...(summary?{}:{responseMimeType:'application/json'})}};
    extract=data=>data.candidates?.[0]?.finishReason==='STOP'&&data.candidates[0].content.parts.filter(c=>!c.thought).map(c=>c.text).join('');
   }
   const response=await transport(url,{method:'POST',headers,body:JSON.stringify(body),credentials:'omit',redirect:'error',signal:AbortSignal.timeout(45000)});
   if(!response.ok){
    await response.body?.cancel();
    return {issue:response.status===429?'Provider limit reached. No automatic retry. Use another available chat or wait for capacity.':
     'Cloud API returned HTTP '+response.status+'. Check model access, billing and credentials. No automatic retry.'};
   }
   const chunks=[];
   let n=0;
   for await(const buf of response.body){
    n+=buf.length;
    if(n>512000)throw Error('Large response');
    chunks.push(buf);
   }
   const answer=extract(JSON.parse(Buffer.concat(chunks).toString()));
   if(typeof answer!=='string'||!answer.trim()||Buffer.byteLength(answer)>28000)throw Error('Incomplete reply');
   return {answer};
  }
 };
}
