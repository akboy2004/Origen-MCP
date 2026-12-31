# Origen MCP 0.33.0 • Hardened V51

**Local test build • 27 December 2026**  
The Node gateway runs independently. The optional Python bridge needs a separately reviewed FastMCP environment. Keep the working installation, its credentials and its configuration in place. Extract this ZIP into a new private directory. No installer, secrets, editor projects or live gateway configuration are included.

## Start with the local checks

Use PowerShell to compare the ZIP hash with the SHA-256 supplied separately before running any code.

```powershell
Get-FileHash .\Origen_MCP_v0.33.0_Hardened_V51.zip -Algorithm SHA256
```

Open PowerShell in the extracted folder. With trusted Node.js 22+ run the following single command. It checks the unpacked file hashes, release metadata and eight local protocol probes. It uses temporary empty configurations. No Python, sign-in, public tunnel or editor is needed.

```powershell
node .\v51_local_test.mjs
```

Look for passed true and probesPassed 8. The host and public release flags stay false. If the manifest fails, use a fresh extraction in an empty directory and keep any reports and configuration outside it. The manifest detects accidental changes. Only an independently trusted ZIP digest can authenticate the package. For individual diagnostics use these commands.

```powershell
node .\origen-mcp\scripts\verify-release.mjs
node .\origen-mcp\src\cli.mjs probe
node .\origen-mcp\src\cli.mjs probe-http
```

Look for version 0.33.0, passed true and three diagnostic tools. An empty server list is normal. For actual setup create a separate configuration outside the source folder. Use a new filename in a private directory. Review any additional server and tool permissions locally with the instructions in origen-mcp/README.md.

```powershell
$cfg = Join-Path $env:LOCALAPPDATA 'Origen-V51-test.json'
node .\origen-mcp\src\cli.mjs init --config $cfg
node .\origen-mcp\src\cli.mjs doctor --config $cfg
```

For a local MCP client, use the absolute Node executable with the absolute path to origen-mcp/src/cli.mjs and the arguments `serve --no-dashboard --config <absolute-test-config>`. Choose a distinct test connection. Never point a public tunnel at this test setup.

## What changed

| Area | Behavior and limits |
|---|---|
| Node 0.33.0 | Rejects forwarded or ambiguous protected headers on the local HTTP transport. Updated Windows build metadata. On rootless Linux the optional ORIGEN_PRLIMIT_SHA256 pin can validate an unmapped system launcher on a read-only /usr mount. Leave it unset on ordinary systems. |
| GitHub owner bridge | A guarded entry point connects the approved inspection routes. Each invocation checks login, numeric subject, OAuth client registration, expiry and audit health. Owner authorization is rechecked before data is returned. |
| Editor diagnostics | Unity uses one fixed Vector3 reflection call. Unreal supports toolset listing and description on loopback port 8000. Blender supports status, scene, mesh, schema, views and asset search. The former generic Blender Python execution tool is excluded. |
| Managed interactions | Session-bound cancellation, session deletion and reverse text sampling or approved forms over the local POST/SSE transport. Duplicate and cross-session responses are refused. |
| Provider login | S256 PKCE with one-time state, issuer check, exact scopes, signed or introspected access tokens and configured assurance policy. A fresh guarded session rechecks enrollment and endpoint choice. No automatic replay of a tool call. |
| App preview | Reviewed HTML becomes a static sandboxed document. Scripts, network resources, tool RPC and active controls are disabled. |
| Asset workflow | Opt-in cache for PBR textures, HDRI and restricted core glTF 2.0. Per-file integrity checks, local SHA-256 manifest, one-use material review and a separate Blender importer. |

## Optional Python bridge

Use Python 3.11+ with reviewed local dependencies. V51 targets the existing FastMCP 4.2.9 API and retains the stable MCP Python SDK 1.x floor of 1.30. Other packages checked include PyJWT, cryptography, httpx, uvicorn, jsonschema and pydantic. There is no automatic package install. Run `python v51_check.py` first. It reports booleans and package versions without printing secrets. Exit 2 means prerequisites remain. The contents check expects a clean extraction and the original manifest. Verify the ZIP digest independently before trusting any bundled code.

Use a separate private local state directory outside the extracted folder. Set ORIGEN_STATE_DIR to its absolute path. On Windows limit its ACL to the owner, SYSTEM and Administrators. V51 uses a read-only Windows PowerShell ACL check, which still needs Windows testing. On POSIX use an owner-only directory with mode 0700. Keep the interpreter, code, state, approved executables and config protected against other writers.

Keep a fresh 32-byte random audit key as 64 hex characters in ORIGEN_AUDIT_KEY in a local secret store. Keep it separate from the database. Supply ORIGEN_ALLOWED_USER, ORIGEN_ALLOWED_USER_ID, ORIGEN_GITHUB_CLIENT_ID, ORIGEN_GITHUB_CLIENT_SECRET and the exact existing reviewed HTTPS origin in ORIGEN_PUBLIC_URL only to the local operator process. Never paste credentials into chat. The origin must have no trailing slash. No DNS or tunnel changes are required by this package.

Initialize only once in a new state directory. The enrollment client ID is the exact downstream OAuth client ID from verified registration. It can differ from the GitHub application ID. Replace the examples below with a real registration and nonsecret consent receipt.

```powershell
python bridge_access.py init
python bridge_access.py enroll --client "REVIEWED_CLIENT_ID" --receipt "local-001" --days 7
python bridge_access.py approve --client "REVIEWED_CLIENT_ID"
python bridge_access.py status --client "REVIEWED_CLIENT_ID"
python bridge_access.py checkpoint
python v51_check.py
```

For the Node bridge configure ORIGEN_NODE_PATH and ORIGEN_NODE_CONFIG as absolute paths. Set ORIGEN_NODE_SHA256 and ORIGEN_NODE_CONFIG_SHA256 to independently reviewed lowercase hashes. Review the full configuration because startup can launch enabled upstream servers. For Blender inspection configure ORIGEN_UVX_PATH and ORIGEN_UVX_SHA256 and use an existing local offline mcp-for-blender 2.6.5 cache and compatible addon on port 9876. Keep these services local.

The optional entry point is `python gateway_v51.py` on 127.0.0.1 port 8767. Run it only in an isolated test environment with no existing listener or forwarder on that port. Use Ctrl+C to stop the test instance. No public activation has been tested or approved. The OAuth bridge and the managed provider host below are separate profiles. GitHub owner approval alone does not prove fresh passkey use.

### Revoke access

```powershell
python bridge_access.py revoke --client "REVIEWED_CLIENT_ID"
python bridge_access.py status --client "REVIEWED_CLIENT_ID"
```

Revocation is terminal for that issuer, subject and OAuth client ID on this managed gateway. Recheck the status after restart. A shared ID revokes all sessions using it. Individual installations need distinct verified identities. Independent copies, already delivered data and completed work remain outside this control. Obtain consent before enrollment. No remote device control is installed.

The audit journal is single-writer. Retain checkpoints independently to detect whole-database rollback. Take an offline protected backup before changes. Keep the old gateway for rollback. Restoring stale authorizations can undo revocation, so reconcile enrollment and checkpoints before resuming.

### Asset review

Downloads are disabled unless ORIGEN_POLYHAVEN is set to reviewed. Enabling them sends the requested asset ID to Poly Haven. Check usage terms, asset license and any rights or attribution before shipping. Available sizes range from 1k to 8k. Packs are limited to 512 MiB with 256 MiB per file and a 4 GiB cache budget. Only available maps are used. Compressed or extended glTF models and external URI references are refused. Review downloaded content and use a separate account or VM for untrusted files. A matching checksum does not guarantee a safe decoder.

1. Call origen_polyhaven_texture with an asset ID, resolution and create_material set to true. This stages maps and requests review. No running scene is edited.
2. Run `python material_review.py` locally to list request IDs, pack names, hashes and deadlines. Check the manifest under the state directory's cache folder against the requested source and files.
3. In a separate shell with only ORIGEN_STATE_DIR set for Origen, use the first command below. The request expires within ten minutes or sooner at token expiry. It is consumed once and enrollment is checked again. The second command is a separate manual import path for operator-reviewed local packs, including HDRI and models.

```powershell
blender --factory-startup --disable-autoexec --python .\blender_import.py -- --request REQUEST_ID SHA256
blender --factory-startup --disable-autoexec --python .\blender_import.py -- "FULL_PACK_DIRECTORY" SHA256
```

Use a new unsaved test scene. The importer creates a material data block, sets the world for an HDRI or imports a model. Assign the new material to a mesh in Blender. It does not save a file. The manual path is a local operator action independent of enrollment. Downloaded packs remain on disk until removed locally.

## Managed host integration

For developers using the V46 managed host, instantiate LocalDuplex with the existing SecureInteractions and a trusted local consent function. Pass it as duplex to LoopbackMCP with the same UnifiedHost, a LocalSessions instance, sse_results=True and stream_progress=True. This is a separate loopback-only ASGI profile. The example in test_v51_wire.py exercises TCP with two sessions and a synthetic SDK peer. Do not use its test approvals or generated tokens for actual work.

Use provider_login.ProviderLogin for each reviewed identity provider profile. Supply failover_login with a FreshSessionFailover instance, a profile per endpoint and a trusted browser callback returning the exact loopback callback URL with code, state and iss. The host owns the interaction and callback capture. Configure verified ACR and AMR meanings with the provider. Passkeys and MFA enrollment happen at the provider. Use reviewed_view.preview with the reviewed App digest and local consent. Treat all preview text as untrusted.

## Verification and open gates

See V51_RESULTS.json for measured results and exclusions. The Linux test environment used the historical MCP 1.29.0 fixture profile. It cannot launch the reviewed V51 OAuth bridge. Hardware credentials, real OAuth and provider switching, live editor connections, real CDN assets, Windows isolation, interactive browser rendering and real ChatGPT acceptance remain unverified. The package leaves production deployment blocked.

```powershell
python -m unittest discover -s . -p "test_*.py"
python host_sdk_smoke.py
python -m unittest test_v51_bridge test_v51_wire
node .\origen-mcp\scripts\protocol-matrix.mjs
node .\origen-mcp\scripts\soak.mjs 5000
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python .\blender_smoke.py
```

Some V46 tests intentionally require exactly MCP 1.29.0. Keep that fixture environment separate. Do not downgrade a live gateway. The optional browser_smoke.py needs a working Chromium installation and Playwright. For Windows Sandbox preparation see V47_REMAINING_INTEGRATION.md. Older documents and reports describe their original builds.
