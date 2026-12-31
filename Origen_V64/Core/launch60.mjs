import {supportedNode} from './connect.mjs';
if(!supportedNode(process.versions.node)){
 console.error('Install trusted Node.js 22.13+, 23.4+ or 24+. Then reopen CONNECT.cmd.');
 process.exitCode=2;
}else{
 const {main}=await import('./install60.mjs');
 await main().catch(reportFailure);
}
function reportFailure(error){
 const message={EEXIST:'A setup lock or existing file is present. Close other installers and inspect the private folder.',
  ENOENT:'A required file is missing. Extract the whole archive and check your private install.',
  EACCES:'Permission denied. Use a private folder owned by your account.',
  ENOSPC:'Free space is insufficient. Check the private drive before retrying.',
  EBUSY:'A file is busy. Close Codex and any other setup window.'}[error.code];
 console.error('Setup stopped. '+(message||(error.code?'Check private folders, runtime and package integrity.':error.message)));
 process.exitCode=2;
}
