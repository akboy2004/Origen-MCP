import http from 'node:http';
import path from 'node:path';
import {randomBytes,timingSafeEqual} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {filterLogs} from './metrics.mjs';
import {removeDisabled,resetPolicies,diagnostics} from './admin.mjs';
import {recipes,createRecipe,checkRecipe} from './recipes.mjs';
import {inspectReadiness,clientReadiness} from './readiness.mjs';
import {listAuditSessions,readAuditReport} from './audit-report.mjs';
import {catalog} from './catalog.mjs';
import {editConfig,setPolicy,addServer,setEnabled} from './manage.mjs';
const ui=await readFile(new URL('./dashboard.html',import.meta.url));
const script=await readFile(new URL('./dashboard.js',import.meta.url));
const css=await readFile(new URL('./dashboard.css',import.meta.url));
async function body(req){if(req.headers['content-type']?.split(';')[0]!=='application/json')throw Error('Expected JSON');let n=0;const parts=[];for await(const chunk of req){n+=chunk.length;if(n>65536)throw Error('Request exceeds limit');parts.push(chunk);}return JSON.parse(Buffer.concat(parts).toString('utf8'));}
export async function dashboard(gateway,port=0,configFile){
 const token=randomBytes(32).toString('hex');let origin;let restartRequired=false;const server=http.createServer(async(req,res)=>{
 const reply=(status,data,type='application/json')=>{res.writeHead(status,{'content-type':type,'cache-control':'no-store','x-content-type-options':'nosniff','referrer-policy':'no-referrer','x-frame-options':'DENY','content-security-policy':"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"});res.end(type==='application/json'?JSON.stringify(data):data);};
 try{if(req.headers.host!==new URL(origin).host||req.headers.origin&&req.headers.origin!==origin)return reply(403,{});
 if(req.method==='GET'&&req.url==='/')return reply(200,ui,'text/html; charset=utf-8');if(req.method==='GET'&&req.url==='/dashboard.js')return reply(200,script,'application/javascript');if(req.method==='GET'&&req.url==='/dashboard.css')return reply(200,css,'text/css');
 const actual=Buffer.from(req.headers.authorization??'');const expected=Buffer.from('Bearer '+token);if(actual.length!==expected.length||!timingSafeEqual(actual,expected))return reply(401,{});
 if(req.method==='GET'&&req.url==='/api/status'){await gateway.checkConfig();return reply(200,{servers:gateway.status(),logs:gateway.logs,approvals:gateway.approvals.list(),mode:gateway.config.mode??'direct',project:gateway.config.project?{name:path.basename(gateway.config.project.root),mode:gateway.config.project.mode,toolCount:(gateway.config.project.mode==='write'&&gateway.config.windowsSandbox!=='isolated'?5:4)+(gateway.config.windowsSandbox?(process.platform==='win32'?2:0):(gateway.config.executions?.length?2:0)),windowsSandbox:gateway.config.windowsSandbox??null,executionCount:gateway.config.windowsSandbox?0:gateway.config.executions?.length??0,executionActive:!!gateway.execution}:null,stopped:gateway.closed,canEdit:!!configFile,restartRequired,audit:gateway.audit?.state??'disabled'});}
 if(req.method==='GET'&&req.url==='/api/readiness'){await gateway.checkConfig();return reply(200,{...await inspectReadiness(gateway.config,{configFile}),sessionStopped:gateway.closed});}
 if(req.method==='GET'&&req.url==='/api/client-readiness')return reply(200,clientReadiness());
 if(configFile&&req.method==='GET'&&req.url==='/api/audit/sessions')return reply(200,await listAuditSessions(configFile));
 if(configFile&&req.method==='GET'&&req.url.startsWith('/api/audit/report?')){const q=new URL(req.url,origin).searchParams;return reply(200,await readAuditReport(configFile,q.get('session'),{server:q.get('server')??undefined,status:q.get('status')??undefined,offset:Number(q.get('offset')??0),limit:Number(q.get('limit')??100)}));}
 if(req.method==='GET'&&req.url==='/api/metrics')return reply(200,gateway.metrics.snapshot());
 if(req.method==='GET'&&req.url==='/api/diagnostics')return reply(200,await diagnostics(gateway.config));
 if(req.method==='GET'&&(req.url==='/api/logs'||req.url.startsWith('/api/logs?'))){const q=new URL(req.url,origin).searchParams;return reply(200,filterLogs(gateway.logs,{server:q.get('server'),status:q.get('status'),limit:q.has('limit')?Number(q.get('limit')):200}));}
 if(req.method==='GET'&&req.url==='/api/recipes')return reply(200,recipes);
 if(req.method==='GET'&&req.url==='/api/catalog')return reply(200,catalog);
 if(req.method!=='POST')return reply(404,{});if(req.headers.origin!==origin)return reply(403,{});
 if(req.url==='/api/recipe/check'){const data=await body(req);const s=createRecipe(data.kind,data.settings);return reply(200,{server:s,diagnostics:await checkRecipe(s)});}
 if(req.url==='/api/refresh'){if(gateway.closed)return reply(409,{error:'Gateway stopped'});await gateway.discover();return reply(200,{});}
 if(req.url==='/api/stop'){gateway.close();return reply(200,{});}
 if(/^\/api\/approval\/[a-f0-9]{32}\/(allow|deny)$/.test(req.url)){const [,,,id,decision]=req.url.split('/');if(!await gateway.checkConfig())return reply(409,{});return reply(gateway.approvals.decide(id,decision==='allow')?200:404,{});}
 if(configFile&&req.url==='/api/config/add'){const data=await body(req);await editConfig(configFile,c=>addServer(c,data));restartRequired=true;return reply(200,{restartRequired});}
 if(configFile&&req.url==='/api/config/disable'){const data=await body(req);await editConfig(configFile,c=>setEnabled(c,data.id,false));gateway.close();restartRequired=true;return reply(200,{restartRequired});}
 if(configFile&&req.url==='/api/config/remove'){const data=await body(req);await editConfig(configFile,c=>removeDisabled(c,data.id));gateway.close();restartRequired=true;return reply(200,{restartRequired});}
 if(configFile&&req.url==='/api/config/reset'){const data=await body(req);await editConfig(configFile,c=>resetPolicies(c,data.id));gateway.close();restartRequired=true;return reply(200,{restartRequired});}
 if(configFile&&req.url==='/api/config/policy'){if(!await gateway.checkConfig())return reply(409,{error:'Configuration changed; restart and review tool metadata'});const data=await body(req);const t=[...(gateway.servers.get(data.id)?.tools.values()??[])].find(x=>x.upstream===data.tool);if(!t||t.digest!==data.digest||!['read','approve','deny'].includes(data.mode)||!t.schemaSupported&&data.mode!=='deny')return reply(409,{error:'Review current tool metadata first'});await editConfig(configFile,async c=>{if(!await gateway.checkConfig())throw Error('Configuration changed');setPolicy(c,data.id,data.tool,data.mode,data.digest);});gateway.close();restartRequired=true;return reply(200,{restartRequired});}
 return reply(404,{});
 }catch{return reply(400,{error:'Invalid request or configuration conflict'});}
 });server.requestTimeout=10000;server.headersTimeout=5000;await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(port,'127.0.0.1',resolve);});origin=`http://127.0.0.1:${server.address().port}`;return {url:`${origin}/#${token}`,close:()=>{server.closeAllConnections();server.close();}};
}
