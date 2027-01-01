import {test} from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import {manager,parseServer} from '../Origen_V64/Core/add-server64.mjs';

test('accepts a URL, a single named entry or a transport declaration',async()=>{
 const url='https://mcp.example.org/mcp';
 const direct=await parseServer(url);
 assert.equal(direct.id,'example-org');
 for(const group of ['servers','mcpServers']){
  const named=await parseServer(JSON.stringify({[group]:{maps:{type:'streamable-http',url}}}));
  assert.deepEqual(named.source,{id:'maps',transport:'http',url});
 }
 assert.equal((await parseServer(url,'custom-name')).id,'custom-name');
 assert.equal((await parseServer('https://github.com/Example/Project.git')).github.repository,'https://github.com/example/project');
});

test('parses quoted paths and reviews npx without installing a package',async()=>{
 const script=path.resolve('My tools','example.mjs');
 const local=await parseServer('node "'+script+'"');
 assert.deepEqual(local.source.args,[script]);
 assert.equal(local.source.command,process.execPath);
 assert.equal(local.id,'example');
 const plan=await parseServer('npx @example/units@1.2.0');
 assert.equal(plan.runner,true);
 assert.equal(plan.id,'units');
 assert.deepEqual(plan.source.args.slice(1),['-y','@example/units@1.2.0']);
 assert.equal(path.basename(plan.source.args[0]),'npx-cli.js');
});

test('requires one supported setup without pasted keys or shell syntax',async()=>{
 for(const text of ['{"mcpServers":{"one":{},"two":{}}}','{"type":"sse","url":"https://example.org/mcp"}',
  '{"url":"https://example.org/mcp","headers":{}}','{"command":"node","env":{}}',
  'http://example.org/mcp','https://example.org/mcp?key=value','https://github.com/example/repo/tree/main',
  'npx --package test','node -e script','node script.js --token example','node a.js && node b.js']){
  await assert.rejects(parseServer(text));
 }
});
test('approval belongs to the most recent preview and expires after five minutes',async()=>{
 let now=100;
 const q={control:()=>false,now:()=>now,db:{prepare:()=>({all:()=>[]})}};
 const m=manager(q,{});
 try{
  const a=await m.request('preview',{text:'https://a.example.org/mcp'});
  const b=await m.request('preview',{text:'https://b.example.org/mcp'});
  assert.ok(a.proof&&b.proof&&a.proof!==b.proof);
  assert.match((await m.request('confirm',{proof:a.proof})).error,/expired or changed/);
  now+=300000;
  assert.match((await m.request('confirm',{proof:b.proof})).error,/expired or changed/);
 }finally{m.close();}
});
