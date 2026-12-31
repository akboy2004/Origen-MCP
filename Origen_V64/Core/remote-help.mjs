// Show only a validated, pre-existing origin and missing setting names. No web requests.
import {isIP} from 'node:net';
export function remoteHelp(env){
 const raw=env.ORIGEN_PUBLIC_URL;
 const lines=['ChatGPT web / mobile   |   Existing private connection',
  'Desktop settings do not register a cloud plugin. Open https://chatgpt.com/plugins in your account.',
  'If already installed, check the bridge and refresh its tools before starting a fresh chat.',
  'For an approved existing service use Add custom MCP server, enter its endpoint or select a configured tunnel and finish sign-in. Availability depends on your account.'];
 if(raw){
  try{
   const url=new URL(raw);
   if(raw!=='https://'+url.hostname||isIP(url.hostname)||!url.hostname.includes('.')||
      url.hostname.length>253||url.hostname.split('.').some(x=>!/^([a-z0-9]|[a-z0-9][a-z0-9-]{0,61}[a-z0-9])$/.test(x))||
      /\.(local|localhost|internal|invalid|test|example)$/.test(url.hostname))throw Error();
   lines.push('Configured address (not contacted): '+url.origin+'/mcp');
  }catch{lines.push('ORIGEN_PUBLIC_URL is invalid. Use the exact reviewed HTTPS origin with no path, credentials or query.');}
 }
 const required=['PUBLIC_URL','GITHUB_CLIENT_ID','GITHUB_CLIENT_SECRET','ALLOWED_USER','ALLOWED_USER_ID','STATE_DIR','AUDIT_KEY'];
 const missing=required.filter(key=>!env['ORIGEN_'+key]);
 if(missing.length)lines.push('Missing for the optional Python owner bridge in this process: '+missing.join(', '));
 lines.push('Use python v52_check.py on the owner PC for dependency and state checks. Never paste secrets into chat.',
 'This check does not start a tunnel, test OAuth or connect your account.');
 return lines.join('\n');
}
