// Release operator only. Read the Ed25519 PEM on stdin, never from a command argument.
import {readFileSync,statSync} from 'node:fs';
import {createPrivateKey,createPublicKey,createHash,sign} from 'node:crypto';
import {basename} from 'node:path';
const sha=x=>createHash('sha256').update(x).digest('hex');
const path=process.argv[2],match=path&&/^Origen_MCP_V([1-9][0-9]{1,4})\.zip$/.exec(basename(path));
if(!match||process.stdin.isTTY||process.argv.length!==3||statSync(path).size>128*1024**2)throw Error('Supply the reviewed release archive and offline signing input.');
const privateKey=createPrivateKey(readFileSync(0));
if(privateKey.asymmetricKeyType!=='ed25519')throw Error('Expected a dedicated Ed25519 release key.');
const der=createPublicKey(privateKey).export({type:'spki',format:'der'});
const archive=readFileSync(path);
const payload=JSON.stringify({product:'Origen MCP',version:Number(match[1]),sha256:sha(archive),bytes:archive.length,expires:Date.now()+14*86400000});
console.error('Public key pin',sha(der));
console.log(JSON.stringify({payload,key:der.toString('base64'),signature:sign(null,Buffer.from(payload),privateKey).toString('base64')}));
