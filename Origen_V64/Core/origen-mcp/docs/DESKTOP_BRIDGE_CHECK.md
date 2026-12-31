# V0.19 — Windows and ChatGPT desktop connection gate

Diagnostic build, not a verified ChatGPT integration. No Windows desktop, ChatGPT account, Unity Editor or Blender instance was accessed in Linux tests. The diagnostic uses a harmless synthetic downstream MCP process. No game project or existing host config is modified. Node.js 22+ required.

## Official connection options (reviewed 2026-12-11)

- [Plugins in ChatGPT](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt) describes local MCP apps on ChatGPT Desktop, subject to host and account availability. Saving a local plugin does not make its tools available on mobile/web.
- [Package your plugin](https://developers.openai.com/plugins/build/plugins) documents portable manifests and personal marketplaces in desktop Work/Codex. It does not establish ordinary Chat Mode eligibility on a specific account.
- [Custom MCP servers](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) uses remote server connections, not direct localhost. [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) requires a runtime API key, tunnel ID and permissions. It is not a verified key-free fallback. Do not expose the local gateway or bypass restrictions.
- [Desktop-only public submission](https://developers.openai.com/plugins/deploy/desktop-only) is partner-restricted. Personal tests do not confer publication eligibility.

## Step 1: isolated downstream proof (Windows PowerShell)

Extract source ZIP, open PowerShell in source root, run:

```powershell
node --version
node src/cli.mjs probe
$kit = Join-Path $HOME ('OrigenBridgeProof-' + [guid]::NewGuid().ToString('N'))
node src/cli.mjs bridge-kit "$kit"
Get-Content -Raw (Join-Path $kit 'instructions.json')
```

The instructions identify the plugin directory, exact one-time tool call, arguments and receipt. The manifest uses the currently running Node executable's absolute path. Only a pinned synthetic echo tool and gateway diagnostics are exposed; no Unity, file tools, terminal recipes or existing production config. The fixture writes a new receipt only once. Do not move the kit after generation; regenerate instead.

Use the supported local plugin installation method available in your ChatGPT Desktop account. Work/Codex tests do not count as normal Chat Mode tests. In an ordinary local ChatGPT thread select the diagnostic plugin if offered. Paste the exact prompt from instructions.json. Verify an actual tool call in the UI, not a prose response. Copy its returned receiptId and run:

```powershell
node src/cli.mjs bridge-check "$kit" 'PASTE_EXACT_RECEIPT_ID'
```

Success means the downstream process recorded matching diagnostic content and the supplied ID. The verifier cannot authenticate the UI, prove model visibility of all blocks or distinguish a local test client from ChatGPT. Record the actual thread surface and tool trace separately. Use a fresh kit after a successful or uncertain call. If the plugin is unavailable, record the host gate as blocked.

## Step 2: actual Unity (after host gate)

Use a disposable Unity project and reviewed installed Unity MCP server. See ENGINE_COORDINATION.md and UNITY_LOCAL_AGENT.md. Configure and enable only the actual reviewed server; run `integration-check ID --reviewed --config PATH` to inspect discovery. Choose a harmless actual read tool, inspect schema and pin reviewed fingerprint with CLI policy command. Keep writes denied until read passes. Load production plugin only via supported host installation; select intended config (default `%USERPROFILE%\.origen-mcp\config.json`, or explicit `--config` in reviewed local plugin manifest). Invoke the actual read tool from normal Chat Mode and compare with Unity Editor. Optionally approve one bounded write to disposable scene, verify in editor, remove test object. Check visual handoff separately. Do not use diagnostic kit to operate a real project.

## Step 3: Windows installer

Inno Setup source and build script now use 0.19.0; stale 0.14.0 identifiers corrected. With trusted installed compiler run `scripts/windows/build.ps1 -Compiler 'C:\Path\To\ISCC.exe'` under existing execution policy. Installer is per-user and version-specific. No actual Windows EXE supplied or verified. Node, Unity and upstream tools must already be installed.

## Gates

1. Synthetic bridge proof with automated local client: testable here.
2. Actual normal Chat Mode call on user's PC: pending.
3. Actual Unity discovery, read, approved write, visual feedback: pending.
4. Actual Windows installer compile/install/uninstall and process/credential controls: pending.

No independent attestation, OS sandbox or guarantee of local tool availability on a specific plan. Gateway needs no model API key itself; optional official tunnel has separate requirements.
