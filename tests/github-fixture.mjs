// Public metadata fixture for a server authored in this repo. No network access.
import {readFile} from 'node:fs/promises';
const sha='d'.repeat(40);
const prefix='https://raw.githubusercontent.com/example/length-mcp/'+sha+'/';
globalThis.fetch=async url=>{
 if(url==='https://api.github.com/repos/example/length-mcp/commits/HEAD')return Response.json({sha});
 if(url===prefix+'origen.mcp.json')return Response.json({schema:1,transport:'stdio',entry:'server.mjs'});
 if(url===prefix+'server.mjs')return new Response(await readFile(new URL('./hub-server.mjs',import.meta.url)));
 throw Error('Unexpected network request');
};
