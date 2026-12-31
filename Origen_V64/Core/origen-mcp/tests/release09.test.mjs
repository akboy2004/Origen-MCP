import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {checkSchema,validateSchema} from '../src/policy.mjs';
import {integrationCheck} from '../src/integration-check.mjs';
const fixture=fileURLToPath(new URL('./advanced-fixture.mjs',import.meta.url));
const base={id:'one',enabled:true,transport:'stdio',command:process.execPath,args:[fixture],tools:{}};
async function config(t,servers){const d=await fs.mkdtemp(path.join(os.tmpdir(),'origen09-'));t.after(()=>fs.rm(d,{recursive:true,force:true}));const file=path.join(d,'config.json');await fs.writeFile(file,JSON.stringify({servers}));return file;}
test('allOf applies every constraint and sibling keywords',()=>{const s={type:'number',allOf:[{minimum:2},{maximum:4}]};checkSchema(s,3);for(const v of [1,5,'3'])assert.throws(()=>checkSchema(s,v));});
test('anyOf handles nullable nested properties',()=>{const s={type:'object',properties:{name:{anyOf:[{type:'string'},{type:'null'}]}},required:['name']};checkSchema(s,{name:null});checkSchema(s,{name:'abc'});assert.throws(()=>checkSchema(s,{name:1}));});
test('oneOf rejects zero or overlapping matches',()=>{const s={oneOf:[{type:'number'},{type:'integer'}]};checkSchema(s,1.5);assert.throws(()=>checkSchema(s,1));assert.throws(()=>checkSchema(s,'x'));});
test('not evaluates nested and boolean schemas',()=>{checkSchema({not:{const:'blocked'}},'ok');assert.throws(()=>checkSchema({not:{const:'blocked'}},'blocked'));checkSchema({not:false},{});assert.throws(()=>checkSchema({not:true},{}));});
test('invalid hidden branches remain quarantined',()=>{for(const s of [{anyOf:[true,{$ref:'https://example.invalid/schema'}]},{not:{pattern:'x'}},{allOf:[]},{oneOf:[{} ,null]},{anyOf:Array(17).fill(true)}])assert.throws(()=>checkSchema(s,{}));});
test('evaluation work limit fails closed rather than becoming a match under not',()=>{let branch={type:'string'};for(let i=0;i<4;i++)branch={anyOf:Array(16).fill(branch)};assert.throws(()=>checkSchema({not:branch},5),/budget/);});
test('multipleOf enforces decimal multiples without floating epsilon bypass',()=>{checkSchema({multipleOf:0.1},0.3);checkSchema({multipleOf:1e-7},3e-7);checkSchema({multipleOf:0.01},-0.03);assert.throws(()=>checkSchema({multipleOf:1},1e-12));assert.throws(()=>checkSchema({multipleOf:0.1},0.30000000000000004));});
test('integration check requires explicit review and an enabled exact target',async t=>{const f=await config(t,[base]);await assert.rejects(integrationCheck(f,'one'));await assert.rejects(integrationCheck(f,'other',{reviewed:true}));const disabled=await config(t,[{...base,enabled:false}]);await assert.rejects(integrationCheck(disabled,'one',{reviewed:true}));});
test('integration check reports unsupported schema without modifying config or starting other server',async t=>{const f=await config(t,[base,{...base,id:'other',command:path.join(os.tmpdir(),'nonexistent-program')}]);const before=await fs.readFile(f);const r=await integrationCheck(f,'one',{reviewed:true});assert.equal(r.connected,true);assert.equal(r.discovered,5);assert.equal(r.supported,4);assert.equal(r.unsupported,1);assert.equal(r.issues[0].tool,'invalid');assert.match(r.issues[0].reason,/pattern/);assert.equal(r.upstreamToolCalls,0);assert.equal(r.hostVerified,false);assert.deepEqual(await fs.readFile(f),before);});
test('integration check surfaces unavailable server without claiming success',async t=>{const f=await config(t,[{...base,command:path.join(os.tmpdir(),'missing-executable')}]);const r=await integrationCheck(f,'one',{reviewed:true});assert.equal(r.connected,false);assert.equal(r.discovered,0);});
test('HTTP integration check sends only initialization and discovery, never tools/call',async t=>{
 const {createServer}=await import('node:http');const methods=[];
 const server=createServer(async(req,res)=>{let b='';for await(const c of req)b+=c;const m=JSON.parse(b);methods.push(m.method);if(m.id===undefined){res.writeHead(202);return res.end();}res.setHeader('content-type','application/json');const result=m.method==='initialize'?{protocolVersion:m.params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'test-http',version:'1'}}:{tools:[{name:'test',inputSchema:{type:'object',properties:{v:{anyOf:[{type:'string'},{type:'null'}]}}}}]};res.end(JSON.stringify({jsonrpc:'2.0',id:m.id,result}));});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));t.after(()=>{server.closeAllConnections();server.close();});const f=await config(t,[{id:'http',enabled:true,transport:'http',url:`http://127.0.0.1:${server.address().port}/mcp`,tools:{}}]);const r=await integrationCheck(f,'http',{reviewed:true});assert.equal(r.connected,true);assert.equal(r.supported,1);assert.deepEqual(methods,['initialize','notifications/initialized','tools/list']);
});
