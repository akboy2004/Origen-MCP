// Example for a private, owner-configured Site MCP server (Node 22+).
// Register this handler as a single tool; never expose an endpoint parameter to the model.
import {invokeRemoteProof} from '../../src/remote-proof-client.mjs';
export function makeSitesProofTool(reviewedUrl){
 const endpoint=new URL(reviewedUrl);
 if(endpoint.protocol!=='https:'||endpoint.username||endpoint.password||endpoint.pathname!=='/mcp'||endpoint.search||endpoint.hash)throw Error('Supply the reviewed synthetic HTTPS /mcp URL');
 const fixed=endpoint.href;
 return {definition:{name:'origen_remote_echo_proof',description:'Invoke a one-time synthetic Origen Gateway diagnostic. No game or filesystem access. Return original result.',inputSchema:{type:'object',properties:{challenge:{type:'string',minLength:48,maxLength:48},code:{type:'string',maxLength:256}},required:['challenge','code'],additionalProperties:false},annotations:{readOnlyHint:false,destructiveHint:false,idempotentHint:false,openWorldHint:true}},handler:args=>invokeRemoteProof(fixed,args)};
}
