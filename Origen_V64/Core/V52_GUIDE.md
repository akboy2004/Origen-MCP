# Origen MCP 0.34.0 • Hardened V52

**27 December 2026 · Local test build · Public deployment disabled by default**

V51 ko alag rakho. Is package ko naye private folder mein extract karo. Existing server, credentials, live project aur client config ko overwrite karne ki zaroorat nahi hai. Node gateway, optional Python OAuth bridge aur managed host alag profiles hain. Kisi ek profile ka test baaki profiles ka proof nahi hai.

## 1. Windows par pehla check

ZIP ka SHA-256 trusted copy se match karo. PowerShell mein extracted folder se ye commands chalao. Node 22+ chahiye. Is check mein sign-in, npm install ya public tunnel ki zaroorat nahi hai.

```powershell
node .\v52_local_test.mjs
$profileDir = Join-Path $env:LOCALAPPDATA 'Origen-V52-test'
node .\setup_v52.mjs $profileDir
$cfg = Join-Path $profileDir 'gateway.json'
node .\origen-mcp\src\cli.mjs doctor --config $cfg
```

Pehle result mein `passed` true aur `probesPassed` 8 chahiye. Setup ko ek naya, pehle se absent folder do. Windows par parent ki permissions pehle check karo. Scripts apne aap ACL change nahi karti. Profile mein zero upstream servers aur five client snippets milenge. In files ko private rakho kyunki inmein local paths hain. Codex TOML aur Claude, Cursor, VS Code, generic JSON snippets ko apne client mein review karke add karo. Existing Origen entry ko replace karne se pehle test connection ko alag naam do. Receipt ka profile ID sirf local inventory ke liye hai. Setup kisi dost ko enroll nahi karta.

Gateway mein approved plugins add karne ke steps `origen-mcp/README.md` mein hain. Pehle test project par read-only start karo. Rollback ke liye test connection stop aur remove karo, purani configuration par wapas jao. Active registry ko purane backup se blindly replace karne par revoked access laut sakta hai.

## 2. Offline Blender preview

Is part ko Python 3.11+, Pillow aur trusted Blender binary chahiye. GitHub, MCP SDK aur FastMCP ke bina bhi ye local command chal sakti hai. Blender ka actual path set karo. Binary ki origin aur hash ko trusted installation record se compare karo. Usi machine par hash nikalna akele authenticity prove nahi karta.

```powershell
$blender = 'C:\PATH\TO\blender.exe'
$pin = (Get-FileHash $blender -Algorithm SHA256).Hash.ToLowerInvariant()
$out = Join-Path $env:LOCALAPPDATA 'Origen-V52-sample'
python .\offline_studio.py --output $out --blender $blender --binary-sha256 $pin --shape cube --size-mm 1000 --color 695f85
```

New output directory mein selected `preview.blend`, original render `preview.png`, metadata-cleaned `share.png`, `review.html` aur `result.json` milenge. Offline command kuch share nahi karti. Cube ya sphere, lowercase RGB aur 50–5000 mm supported hain. Doosre run mein naya output folder aur `--reference "C:\PRIVATE\match.png" --correct` use kar sakte ho. Trusted single-frame PNG 16 MiB aur 4096×4096 tak rakho.

Correction fixed camera, same mesh aur same lighting ke comparison ke liye hai. Center area se RGB estimate hota hai. Maximum do additional render attempts mein sirf kam full-frame RGB error wala result select hota hai. 4×4 grid mein worst tile zero-based x,y se dikhta hai. Reference matching ke liye size normalize hota hai. A cropped photo, different camera, face ya mesh ke liye score quality approval nahi deta. Included example `evidence/V52_Blender_Review.html` ko offline open karke Reference, Before, Difference aur Final dekho. Actual test mein mean absolute RGB error 22.306 se 1.275 hua, 0–255 scale par.

## 3. Approved batches aur project recovery

Bound project mein `origen_engine_inspect` se approved route aur exact fingerprint lo. `origen_engine_preflight` zero tool calls karta hai. Optional executor ke liye local gateway launch se pehle us process mein `ORIGEN_REVIEWED_BATCH=1` set karo. Alag se client restart karna pad sakta hai. `origen_engine_batch` ko `steps` array mein 1–8 objects do. Har step mein `server`, gateway route as `name`, exact `arguments` aur `expectedFingerprint` zaroori hain. Local batch review ke baad edit policy individual approval bhi maang sakti hai. Output mein progress, native blocks aur structured step results hain. Error, uncertainty, size limit ya cancellation par baaki steps rukte hain. Completed effects editor mein reh sakte hain. Reconnect ke baad actual scene inspect karo. Output se naye arguments banane ke liye naya reviewed batch chahiye.

Multi-file patch sirf disposable Unity project ki existing supported Assets text files ke liye hai. Unity band rakho. Edited scripts next open par execute ho sakti hain. Config, plan aur diff private rakhna. Example JSON mein hash ko actual file ke lowercase SHA-256 se replace karo.

```json
[{"path":"Assets/Notes.txt","expectedSha256":"REPLACE_WITH_64_HEX","edits":[{"before":"unique old text","after":"new text"}]}]
```

```powershell
node .\origen-mcp\src\cli.mjs project-bind "D:\DISPOSABLE\UnityTest" write --reviewed --config $cfg
$plan = Join-Path $profileDir 'plan.json'
node .\project_review.mjs $cfg $plan
node .\project_review.mjs $cfg $plan --apply-reviewed REVIEW_DIGEST
node .\origen-mcp\src\cli.mjs project-restore BACKUP_RECEIPT --reviewed --config $cfg
```

Pehla review poora unified diff stdout par aur digest stderr par deta hai. Apply se pehle project root, har line aur exact digest check karo. Restore last command sirf undo ke liye hai. 8 unique files tak, maximum 64 KiB per file. Git-compatible diff ko Git se verify kiya hai. Isse koi commit ya push nahi hota. Failure par reverse order mein receipts restore karne ki koshish hoti hai. Agar config ya current file badli hai to manual review lag sakta hai. Crash, concurrent writes, editor effects aur whole-project rollback ke liye atomic guarantee nahi hai.

## 4. Optional owner bridge

Use Python 3.11+ with reviewed local dependencies. V52 targets the existing FastMCP 4.2.9 API and retains the stable MCP Python SDK 1.x floor of 1.30. Other packages checked include PyJWT, cryptography, httpx, uvicorn, jsonschema and pydantic. There is no automatic package install. Run `python v52_check.py` first. It reports booleans and package versions without printing secrets. Exit 2 means prerequisites remain. The contents check expects a clean extraction and the original manifest. Verify the ZIP digest independently before trusting any bundled code.

Use a separate private local state directory outside the extracted folder. Set ORIGEN_STATE_DIR to its absolute path. On Windows limit its ACL to the owner, SYSTEM and Administrators. V52 uses a read-only Windows PowerShell ACL check, which still needs Windows testing. On POSIX use an owner-only directory with mode 0700. Keep the interpreter, code, state, approved executables and config protected against other writers.

Keep a fresh 32-byte random audit key as 64 hex characters in ORIGEN_AUDIT_KEY in a local secret store. Keep it separate from the database. Supply ORIGEN_ALLOWED_USER, ORIGEN_ALLOWED_USER_ID, ORIGEN_GITHUB_CLIENT_ID, ORIGEN_GITHUB_CLIENT_SECRET and the exact existing reviewed HTTPS origin in ORIGEN_PUBLIC_URL only to the local operator process. Never paste credentials into chat. The origin must have no trailing slash. No DNS or tunnel changes are required by this package.

Initialize only once in a new state directory. The enrollment client ID is the exact downstream OAuth client ID from verified registration. It can differ from the GitHub application ID. Replace the examples below with a real registration and nonsecret consent receipt.

```powershell
python bridge_access.py init
python bridge_access.py enroll --client "REVIEWED_CLIENT_ID" --receipt "local-001" --days 7
python bridge_access.py approve --client "REVIEWED_CLIENT_ID"
python bridge_access.py status --client "REVIEWED_CLIENT_ID"
python bridge_access.py checkpoint
python v52_check.py
```

For the Node bridge configure ORIGEN_NODE_PATH and ORIGEN_NODE_CONFIG as absolute paths. Set ORIGEN_NODE_SHA256 and ORIGEN_NODE_CONFIG_SHA256 to independently reviewed lowercase hashes. Review the full configuration because startup can launch enabled upstream servers. For Blender inspection configure ORIGEN_UVX_PATH and ORIGEN_UVX_SHA256 and use an existing local offline mcp-for-blender 2.6.5 cache and compatible addon on port 9876. Keep these services local.

The optional entry point is `python gateway_v52.py` on 127.0.0.1 port 8767. Run it only in an isolated test environment with no existing listener or forwarder on that port. Use Ctrl+C to stop the test instance. No public activation has been tested or approved. The OAuth bridge and the managed provider host below are separate profiles. GitHub owner approval alone does not prove fresh passkey use.

### Revoke access

```powershell
python bridge_access.py revoke --client "REVIEWED_CLIENT_ID"
python bridge_access.py status --client "REVIEWED_CLIENT_ID"
```

Revocation is terminal for that issuer, subject and OAuth client ID on this managed gateway. Recheck the status after restart. A shared ID revokes all sessions using it. Individual installations need distinct verified identities. Independent copies, already delivered data and completed work remain outside this control. Obtain consent before enrollment. No remote device control is installed.

The audit journal is single-writer. Retain checkpoints independently to detect whole-database rollback. Take an offline protected backup before changes. Keep the old gateway for rollback. Restoring stale authorizations can undo revocation, so reconcile enrollment and checkpoints before resuming.

### Review queue

Pillow install aur private state ready hone ke baad hi bridge process mein `ORIGEN_STUDIO=reviewed` opt in karo. Default profile ke 17 tools hain. Reviewed profile ke 4 extra tools hain. Server ka private state directory aur secrets kisi client ko mat do.

1. Approved client se `origen_preview_request` call karo. Example arguments `{"engine":"blender","shape":"cube","color":"695f85","size_mm":1000}`. Client ko job ID aur plan pin milte hain. Request khud editor launch nahi karti.
2. Operator machine par same protected state use karke `python studio.py list` chalao. Client, job ID aur full plan verify karo. Blender ke liye neeche pehla command use karo. Unity/Unreal ke liye export path use karo.
3. Local review ke liye `python studio_console.py` open kar sakte ho. Tk aur Pillow ImageTk chahiye. Refresh karke job select karo. Full-size `JOB-review/share.png` aur `review.html` inspect karo. Private details visible hain to deny karo. Metadata scrub visible data ko hide nahi karta.
4. Sirf image approve karne par release command use karo. Requesting client `origen_preview_collect` mein job ID dekar text metrics aur native PNG ek baar le sakta hai. Interrupted delivery repeat nahi hoti. `origen_preview_history` mein client apne recent jobs dekh sakta hai. Collected job ka ID next request ke optional `parent` mein use karo. `origen_preview_cancel` future collection rokta hai.
5. `pause` saare outstanding Studio previews cancel karta hai aur restart ke baad bhi naye requests block rakhta hai. `resume` sirf naye previews allow karta hai. Baaki gateway routes alag hain. Already running render finish ho sakta hai. Already copied files, exported plans aur delivered images wapas nahi li ja sakti.

```powershell
python studio.py render JOB PLAN_SHA256 --blender $blender --binary-sha256 $pin
python studio.py release JOB IMAGE_SHA256
```

Alternative operator actions ko need ke hisaab se use karo.

```powershell
python studio.py deny JOB PLAN_SHA256
python studio.py status
python studio.py pause
python studio.py resume
```

Queue mein 64 jobs tak hain. Deadline token expiry aur 30 minutes mein jo pehle aaye. Expired DB rows next use par hat jaati hain. Render files disk par rehti hain. Private disk usage check karo. Selected attempt `JOB-render/NUMBER/preview.blend` mein hai. Claim consume hone ke baad failure aaye to job deny karke nayi review request lo.

### Unity aur Unreal handoff

```powershell
python studio.py export JOB PLAN_SHA256
python studio.py prepare JOB PLAN_SHA256 --png "C:\PRIVATE\capture.png"
```

In commands ke beech manually editor preview aur capture karo. Operator sirf exported JOB.json ko copy kare. Kisi external JSON ya original game project ka use mat karo. Digest mismatch par Cancel karo. Exported file ko reuse karne se consent ya expiry automatically verify nahi hote.

- Unity mein `editors/OrigenPreview.cs` disposable project ke Assets/Editor mein rakho. Tools → Origen → Review V52 preview se file select karo. Confirmation par additive unsaved scene mein primitive create hota hai. Undo aur close without saving verify karo. Shader support par color depend karta hai. Separate game-view example `origen-mcp/examples/unity/OrigenVisualCapture.cs` bhi included hai.
- Unreal mein disposable empty map aur enabled local Python editor support chahiye. File ko project ke Saved/OrigenPreview.json mein rakho. Reviewed `editors/unreal_preview.py` manually run karo. Transient actor default material use karta hai. Transaction, Undo aur map discard verify karo. MetaHuman fitting included nahi hai.
- `prepare` ke saath optional `--reference LOCAL.png` se comparison milega. Fresh rendered image select karo. Content origin operator ko verify karna hai. Release ka decision alag hai.

### Poly Haven aur trusted host

V51_GUIDE.md ke Asset review section ka local importer workflow compatible hai. V52 mein optional `--swatch` ko Blender argument separator `--` ke turant baad aur `--request` ya pack directory se pehle rakho. Texture pack verified hone ke baad ek nayi UV sphere par material assign hota hai. Unsaved test scene aur Object mode required hain. Real downloads opt-in hain. License, source, resource usage aur pack ko independently review karo.

Managed host ke liye `provider_callback.local_failover(coordinator, profiles, open_reviewed)` ko trusted async browser opener do. Return True only after explicit consent. Loopback redirect exact 127.0.0.1 port and /callback path use karta hai. Provider ko code, state aur iss return karne honge. Default timeout 120 seconds hai. Session transfer ya automatic replay nahi hota.

`reviewed_view.reviewed_action` developer API same pinned App ke owning tool ko ek baar locally approved arguments se dispatch karti hai. Trusted host `secure_interactions.review_digest` se local action policy pin banata hai. Policy contains app resource digest as app, method tools/call and params with server_id, name and arguments. Trusted confirm callback ko sanitized document aur exact policy milti hai. App aur action ko confirmation ke baad recheck kiya jaata hai. Never accept policy or consent from the iframe. Remote JavaScript aur browser-to-tool RPC disabled hain. Examples ke liye test_v52.py dekho.

## 5. Verification aur pending work

| Area | V52 mein evidence | Abhi kya khula hai |
|---|---|---|
| Multi-client, friend setup | Five snippets, profile receipt, overwrite refusal, local revoke checks | Actual second PC, distinct verified OAuth registrations, ChatGPT mobile/desktop, Claude, Cursor, VS Code aur Fable/Infinall compatibility |
| Editor changes aur image return | Real Blender local render, synthetic PBR assignment, comparison, approval, one-use native PNG test | Unity/Unreal compile, actual undo, target Blender addon, real CDN, complex edits, MetaHuman aur live ChatGPT image receipt |
| Batch, long tasks aur memory | Two simulated servers, progress, cancellation, stored job lineage, prior journals and checkpoints | Real crash recovery, full autonomous continuation, dynamic chaining, measured token savings |
| Project edits | Git diff check, conflict and recovery tests | Whole-project rollback, unrestricted shell, autonomous Git push excluded |
| OAuth, failover, Apps | Local TCP callback, policy fixtures, trusted host action and sanitizer | FastMCP live login, GitHub token renewal, MFA/passkey, outage failover, browser and GUI acceptance |
| Security, performance, installation | Linux test evidence and private side-by-side setup | Windows ACL, DPAPI, Job Object, Sandbox, startup and alert delivery, EXE signing, published packages, low-end PC benchmark and independent audit |

See V52_RESULTS.json for measured counts. Prior V51 guides and results describe the historical package. The Python regression fixtures use MCP 1.29.0 separately. Keep the live version gate intact. For additional local verification use `node --test checks52.test.mjs` with Git available, `python -m unittest test_v52` in the isolated fixture environment and `python studio_smoke.py BLENDER_ABSOLUTE_PATH REVIEWED_SHA256` for a real background Blender test. Never enable public access based on these tests alone.
