// Local implementation compatibility probes; not official SDK conformance.
import {fileURLToPath} from 'node:url';
import {PROTOCOLS} from '../src/rpc.mjs';
import {probe} from '../src/probe.mjs';
import {probeHttp} from '../src/http-probe.mjs';
const entry=fileURLToPath(new URL('../src/cli.mjs',import.meta.url));
const results=[];
for(const protocol of PROTOCOLS){results.push(await probe(entry,{protocol}),await probeHttp({protocol}));}
console.log(JSON.stringify({passed:results.every(x=>x.passed),count:results.length,officialConformance:false,hostVerified:false,results},null,2));
