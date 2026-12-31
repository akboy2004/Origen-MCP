import { test } from 'node:test';
import assert from 'node:assert/strict';
import { serveHttp } from '../src/http-server.mjs';
import { randomBytes } from 'node:crypto';
test('reject forwarded and unrelated browser origins before creating a session', async () => {
  const token=randomBytes(32).toString('hex');
  const app=await serveHttp({close(){}},{token});
  try {
    for (const [key,value,status] of [['x-forwarded-for','127.0.0.1',400],['forwarded','for=127.0.0.1',400],['origin','https://example.invalid',403]]) {
      const res=await fetch(app.url,{method:'POST',headers:{authorization:'Bearer '+token,[key]:value},body:'{}'});
      assert.equal(res.status,status);
    }
  } finally { app.close(); }
});
import { limitedLaunch } from '../src/process-limits.mjs';
test('an incorrect operator pin stops the Linux launcher', {skip:process.platform!=='linux'}, async()=>{
  const saved=process.env.ORIGEN_PRLIMIT_SHA256;
  try {
    process.env.ORIGEN_PRLIMIT_SHA256='0'.repeat(64);
    await assert.rejects(limitedLaunch({command:process.execPath,args:[]},{cpuSeconds:1}),/Trusted system/);
  } finally {
    if(saved===undefined) delete process.env.ORIGEN_PRLIMIT_SHA256;
    else process.env.ORIGEN_PRLIMIT_SHA256=saved;
  }
});
