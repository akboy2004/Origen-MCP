# Origen MCP v0.32 — remote ChatGPT proof

## Scope and account restrictions

This is a **real, isolated synthetic end-to-end diagnostic**, not a working production remote engine bridge. All previous STDIO, local HTTP, project policies and approvals remain available. It does not modify Codex or ChatGPT configuration, start an internet tunnel, require an AI API key, or install a plugin. Normal Chat Mode execution has not been verified. The official [custom MCP availability guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) documents full custom MCP on ChatGPT web for Business and Enterprise/Edu. Desktop STDIO/HTTP registration and local Codex success are not proof of web Chat eligibility. [Sites-hosted plugins](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites) are another supported plugin workflow, subject to Sites access, publishing and plugin permissions. Building or editing Sites may consume Codex usage. No entitlement or quota is bypassed.

## Upgrade safely on Windows

Extract the v0.32 source archive to a new directory, e.g. `D:\OrigenMCP\v0.32\origen-mcp`. Leave v0.31 and its installed plugins untouched until the new proof is verified. The existing `%USERPROFILE%\.origen-mcp\config.json` and project files are never used by the remote proof.

```powershell
cd 'D:\OrigenMCP\v0.32\origen-mcp'
node src/cli.mjs --version
node src/cli.mjs probe-http
$kit = Join-Path $HOME ('OrigenRemoteProof-' + [guid]::NewGuid().ToString('N'))
node src/cli.mjs remote-proof "$kit" --reviewed --port 8765
```

Keep that terminal open. The command generates a new kit and prints a localhost URL, one-time challenge, exact synthetic code, prompt and expiry. It listens on `127.0.0.1` only, for ten minutes (or until Ctrl+C). It refuses `--config` and pre-existing kit directories. It launches only its own fingerprint-pinned synthetic downstream fixture. Public discovery shows exactly two tools, `origen_ping` and the synthetic echo; the challenge is not advertised in the tool definition. There is no general-purpose command, status, file, project, resource, prompt or engine access. Echo requires the exact generated challenge and code, creates one receipt in the new kit, and returns the original downstream structured result. There are request-size, connection, concurrency, lifetime and total-request limits. An anonymous endpoint may still be exhausted by third parties; stop the test and generate a fresh kit if necessary. The nonce is not user authentication. Only synthetic data belongs here.

In a second terminal, verify without consuming the echo:

```powershell
cd 'D:\OrigenMCP\v0.32\origen-mcp'
node src/cli.mjs remote-proof-check-url http://127.0.0.1:8765/mcp --reviewed
```

## Remote test only if the account supports it

First check **ChatGPT web** (not the desktop local MCP form) for a custom remote MCP connection or an eligible Sites plugin flow. If the account does not support either route, stop; no server changes can grant the missing host permission. Do not start a public tunnel merely to try to bypass a plan restriction.

If permitted, use an HTTPS development tunnel from a provider you trust **only to port 8765 of the disposable proof**. Configure the tunnel to rewrite the upstream `Host` to `127.0.0.1:8765`; the local listener refuses other hostnames and browser Origin headers. For example, if ngrok is already installed and authenticated, review `ngrok http --help`, and use `ngrok http http://127.0.0.1:8765 --host-header=127.0.0.1:8765` if that flag is supported by your version (newer ngrok documents traffic policy as its replacement). Tunnel service terms, pricing, account requirements and provider logging apply. No tunnel binary is installed or started by Origen. Verify the provider-issued HTTPS URL in the second terminal:

```powershell
node src/cli.mjs remote-proof-check-url 'https://YOUR-PROVIDER-URL/mcp' --reviewed
```

Replace the placeholder with the real HTTPS endpoint. A successful check proves network/transport reachability, not ChatGPT execution. In the eligible web connection form use the HTTPS `/mcp` URL and no authentication **only for this anonymous synthetic proof**. Install the resulting private plugin, choose it in a new normal Chat conversation, and send the exact prompt from the local kit. Check the actual tool trace. In PowerShell, after obtaining the receipt ID from the actual tool response:

```powershell
node src/cli.mjs bridge-check "$kit" 'ACTUAL_RECEIPT_ID'
```

If the second terminal does not have `$kit`, use the full kit path printed at startup. A receipt verifies that the local fixture was called, not the identity of the remote caller; separately verify the ChatGPT tool trace. Stop the proof and the tunnel with Ctrl+C after the test, and remove the temporary remote plugin. Do not tunnel the dashboard, `serve-http`, any engine MCP, or general file/command tools. Do not use the temporary proof URL for public plugin submission.

## Sites-hosted plugin option

`examples/sites-proof/adapter.mjs` provides a tested Node server-side adapter that can be included with the source in an eligible private Site MCP backend. The owner configures a fixed HTTPS URL; model arguments are only `challenge` and `code`. `makeSitesProofTool(url)` returns a tool definition and async `handler` returning the original synthetic downstream result. Register that definition/handler with the Site's supported MCP server runtime. No Site has been created or published by this release; the adapter requires the runtime and network permissions to be verified. Do not let callers supply arbitrary URLs, put the challenge into the hosted configuration or expose the general gateway. A private Site can still transmit tool calls via its HTTPS provider, so use only this synthetic fixture. See the official Sites hosting guide above.

Suggested Site creation prompt (only if the feature is available):

> Create a private Site with an MCP plugin that exposes exactly one tool, `origen_remote_echo_proof`. Use the attached Origen source `examples/sites-proof/adapter.mjs` with its dependencies in a supported server-side runtime. Configure the fixed, owner-reviewed HTTPS diagnostic URL in server-side configuration, never in tool arguments. Preserve the tool schema and original downstream result. Do not publish publicly, add other tools, use model APIs, access local files, or simulate receipt IDs. Show the real tool discovery and one actual invocation trace. If the Site cannot make the required HTTPS connection, report the blocker without inventing a workaround.

## Production remote integration is a separate gate

Do not use this test endpoint for real Unity, Blender or project tasks. For permitted production remote access, use a properly authenticated remote MCP resource server (e.g. compatible OAuth 2.1 or authorized Secure MCP Tunnel), per-user and per-tool authorization, allowlisted and reviewed engine tools, local approvals, audit, key rotation and a separate threat-model review. Existing `serve-http` requires a strong `ORIGEN_HTTP_TOKEN`, checks Host/Origin, and binds loopback. It is not by itself a ChatGPT-web OAuth resource server. Production authentication/relay and real engine end-to-end testing remain pending; do not disable auth, relax host validation or share your tokens. Official references: [custom connection](https://developers.openai.com/api/docs/guides/custom-mcp-server), [MCP authentication](https://developers.openai.com/plugins/build/auth), [secure tunnels](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels).
