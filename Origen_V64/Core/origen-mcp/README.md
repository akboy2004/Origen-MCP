# Origen MCP Gateway

**One gateway, approved tools.** Local-first development preview v0.34.0 by OrigenTechnologies (MIT).

Origen aggregates explicitly configured MCP servers and routes approved tools to them. It does not need its own AI API or cloud service. This is a tested development core, not a production sandbox. ChatGPT Plus normal Desktop Chat Mode compatibility remains unverified. The gateway cannot grant platform permissions that an AI client does not support.

For the combined V52 distribution, see [V52_GUIDE.md](../V52_GUIDE.md) before setup. Store profiles and reports outside the extracted tree.

## Quick start

Use a supported, patched Node.js 22+ runtime. No external npm dependencies are required. Extract the source ZIP and open a terminal in the source folder.

Windows PowerShell:

```powershell
node --version
npm test
node src/cli.mjs init
node src/cli.mjs doctor
node src/cli.mjs client-config codex
```

Alternatively review and run `scripts/setup.ps1` under your existing PowerShell execution policy. On Linux/macOS use `sh scripts/setup.sh`. The setup scripts do not download software, modify existing client settings or request administrator rights. `init` refuses to overwrite an existing configuration; use `doctor` if it already exists. Windows PowerShell setup has not been executed in this environment.

The default config is `%USERPROFILE%\.origen-mcp\config.json` or `~/.origen-mcp/config.json`. Supply `--config PATH` or set `ORIGEN_CONFIG` to select a separate config. Stop all existing gateway sessions before editing configuration; restart them to apply new policy. A stale config lock after a crashed writer must be inspected and removed locally only when no writer is active.

## Add an MCP server safely

```text
node src/cli.mjs catalog
node src/cli.mjs add server.json
node src/cli.mjs enable my-server --reviewed
node src/cli.mjs discover
node src/cli.mjs policy my-server tool_name approve EXACT_REVIEWED_SHA256
```

Replace placeholders with your actual reviewed server ID, tool name and discovered fingerprint. `add` saves a disabled server with no permissions, even if the input requests enabled or approved tools. Inspect the exact executable, arguments, installation source and version before enabling. `enable` explicitly launches nothing until the next discovery/host startup. `discover` does launch enabled processes; it is not merely a passive inspection. For supported JSON-based clients, `import CLIENT_JSON KEY NEW_ID` imports an existing server in the same disabled state. Absolute executable paths are required; shell wrappers and embedded client credentials are intentionally not imported. See [integration recipes](examples/README.md).

Policy `read` is a user classification, not a guaranteed read-only boundary. `approve` requires a single local approval of the exact arguments. `deny` removes the approval and fingerprint. The pin detects changes to tool metadata, not to the executable or runtime behavior. Never approve generic unrestricted script/command executors or sensitive data access. `disable ID` disables the server for the next session. Use the live dashboard stop action to halt the current session first.

## Client setup

For Codex, from the source directory (verify `codex mcp add --help` in your installed version):

```powershell
$node = (Get-Command node).Source
$entry = (Resolve-Path .\src\cli.mjs).Path
codex mcp add origen-mcp -- $node $entry serve
codex mcp list
```

Or generate a configuration snippet with `node src/cli.mjs client-config codex`. Other supported export formats are `generic`, `claude`, `cursor` and `vscode`. Merge the snippet into the appropriate existing configuration yourself; do not overwrite other servers. Exported formats have local automated tests, but actual AI client compatibility has not been tested in this environment.

For ChatGPT Desktop, use the separate portable local plugin ZIP with your host's supported local-plugin installation flow, if available. It requires `node` on the host's PATH. Ask **normal Chat Mode** to execute `origen_ping`, then verify an actual tool trace and returned JSON. Repeat for `origen_version`. The expected ping result is `{"gateway":"Origen MCP","status":"connected"}`. Model-generated imitation is not evidence. If the host/account does not allow local tool invocation, document it as unsupported; do not expose localhost publicly or bypass platform restrictions.

## Remote ChatGPT diagnostic (v0.32)

Use `remote-proof` only for a short-lived synthetic connectivity check. It uses the existing gateway and a disposable downstream echo server, not your project configuration. It is separate from the bearer-protected full gateway. It does not grant ChatGPT Plus additional tool permissions. See [remote proof and Sites integration](docs/REMOTE_CHATGPT_PROOF.md) before starting a tunnel.

## Dashboard

The MCP process prints a private dashboard URL to stderr. Open that exact URL locally. Never share it or give it to the AI; if a host exposes the URL to its model or other untrusted processes, do not treat the approval UI as an independent security boundary. The bearer token is in the fragment, removed from the displayed URL on load. A standalone `node src/cli.mjs dashboard` starts a separate management session; it cannot approve calls in another running gateway process.

The dashboard shows discovery, tool schemas, fingerprints, policy, approvals, catalog and recent activity. It can add a disabled server, stage a policy change or disable a server. Policy changes stop the current gateway session; restart all other running sessions to apply. To enable a new server, use the explicit CLI review step. Emergency stop denies outstanding approvals and prevents new calls; it cannot undo already executed actions or guarantee that a child process's descendants stop. Browser UI smoke testing remains blocked in the development environment; authenticated dashboard APIs have been tested.

## Smart mode

```text
node src/cli.mjs mode smart
```

Restart the gateway. Instead of listing every approved tool, the host receives three diagnostics plus `origen_search_tools` and `origen_invoke_tool`. Search by relevant keywords, optionally specify a server ID, and use the exact returned namespaced tool name with its argument object. Results are bounded to 10 matches and 128 KiB of definitions. Tool policy, pins, validation and approval remain in force. Switch back with `mode direct` if a client cannot use dynamic discovery. The search is deterministic keyword matching, not semantic embedding. No claim of actual model-token savings is made; run `npm run benchmark` for a synthetic schema-byte comparison and search timings.

## Local HTTP transport (experimental)

A separate supported local client can use the single-session, authenticated POST/JSON Streamable HTTP subset. Generate a strong random token locally and keep it out of logs and model context:

```powershell
$env:ORIGEN_HTTP_TOKEN = node -e "console.log(require('node:crypto').randomBytes(32).toString('hex'))"
node src/cli.mjs serve-http --port 0
```

Use the printed loopback endpoint `/mcp` and a Bearer header in a compatible client. The token must contain 32–256 safe ASCII characters. The implementation requires session and protocol headers after initialization; GET/SSE push, OAuth, resumability and multi-client sessions are not implemented. Never forward the port to the public internet. This interface does not make ChatGPT browser access possible by itself.

## Audit and distribution

Use `serve --audit` or `serve-http --audit` to enable an optional local JSONL audit file in the configuration directory's `audit` subdirectory. Logs contain timestamps, server/tool names and statuses only, not arguments or results. Each session is capped at 1 MiB; the user manages old files. The dashboard shows audit state. Logs are not tamper-proof. Default logs are in memory only.

The source ZIP, portable local plugin ZIP and offline npm tarball are development artifacts. The tarball may be installed into a local prefix using `npm install --offline --ignore-scripts --prefix <your-directory> <path-to-tarball>`; this is a local package, not a published npm release. Use the source ZIP to run the full tests and benchmark. Cross-platform CI is provided but has not run on GitHub. See [release gates](docs/RELEASE_PLAN.md) and [security policy](SECURITY.md).

## Current scope and limitations

Implemented: stdio downstream/upstream, basic Streamable HTTP downstream/upstream, upstream POST SSE response parsing, multiple servers, namespacing, paginated discovery, explicit opt-in, tool fingerprints, bounded schema subset, local single-use approvals, timeout/recovery, local dashboard and config management, smart search, client exports/import, curated integration references, optional audit logs, local setup scripts, packaging and synthetic tests.

Pending: actual ChatGPT Plus normal-chat invocation, real game engines, full official SDK and current protocol conformance, full modern and legacy extensions, full OAuth provider verification, robust OS sandbox and resource quotas, verified Windows/macOS integration, independent audit, long-duration real workload and public release. See the latest V0.27 guide below for implemented subsets. Registry DNS prevented installing the official SDK. Do not claim current-spec conformance.

## V0.3 administration, artifact staging, and resource controls

See [the 40-change implementation inventory](docs/CHANGELOG-0.3.md). Stop all gateway sessions before editing shared configuration. The following are local commands only, not model-accessible administrative tools. Use your existing config path with `--config PATH` when needed.

```text
node src/cli.mjs validate
node src/cli.mjs list
node src/cli.mjs backup config-backup.json
node src/cli.mjs profile game-dev.json blender unity
node src/cli.mjs diff game-dev.json
node src/cli.mjs clone blender blender-test
node src/cli.mjs rename blender-test test-scene
node src/cli.mjs remove test-scene
node src/cli.mjs restore config-backup.json --reviewed
node src/cli.mjs reset-policies blender
```

Profiles contain selected servers, disabled with no permissions; review and enable separately, and use `--config game-dev.json` to select the profile. Backups preserve full configuration and may contain sensitive paths or launch arguments: keep them private. Restore disables every server and clears permissions. Clone does not copy approvals. Remove never deletes upstream files. The `diff` command compares serialized server configuration and may report ordering-only differences.

### Verified standalone local artifact staging

```text
node src/cli.mjs verify-artifact /path/to/reviewed-server.mjs SHA256
node src/cli.mjs stage-artifact example /path/to/reviewed-server.mjs SHA256 --reviewed
node src/cli.mjs doctor
```

Use an independently obtained trusted checksum; a checksum alone does not establish publisher trust. The gateway copies a single standalone `.mjs` file into its local artifact directory, stores its digest, and saves a disabled configuration without permissions. It checks the file and expected launch shape again before spawning. This is not a full package manager: no package dependency installation, signature validation, OS sandbox, or protection from a malicious local user modifying files between check and execution. Imports and existing executable configurations still require manual review. Removing a server does not remove artifact files. Do not use a script requiring other local files or downloaded dependencies unless its complete execution environment is separately reviewed.

### Limits and cancellation

Set limits using the `limits ID JSON` command or edit the local config with all hosts stopped. Example server fields:

```json
{"limits":{"callTimeoutMs":15000,"discoveryTimeoutMs":5000,"maxTools":300,"maxArgumentBytes":65536,"maxResultBytes":262144,"cooldownMs":3000}}
```

Root `approvalTimeoutMs` accepts 1,000–120,000 ms, default 45,000. Call timeout is 100–60,000 ms; discovery request/handshake timeout is 100–15,000 ms (not a total multi-page deadline). Result limits apply after upstream reception; global transport bounds still apply. An oversized or timed-out result does not prove the upstream action did not happen. Cancellation prevents new dispatch where possible and rejects pending local approvals; it does not undo already-dispatched actions; v0.4 relays best-effort upstream cancellation and bounded numeric progress for the supported 2024–2025 wire protocols. Tool schemas outside the implemented subset are now hidden rather than failing only when called. Explicit destructive annotations downgrade a configured read tool to approval; absent/false annotations are not evidence of safety.

Smart search also accepts `mode` (`read` or `approve`), `offset`, and `limit` (1–10). Results remain subject to the response-size limit. Dashboard adds runtime health and local diagnostics, search/visibility filters, progressive tool display, metadata log filtering/export, reset/removal controls and expiry display. Rendering and user-interaction checks require a local browser outside the blocked development environment. The metrics are gateway-only, recent latency samples—not model token use, upstream performance, or whole-PC resource usage.


## V0.4 — Integration setup, bundle staging and progress

See [the 40-change inventory](docs/CHANGELOG-0.4.md). The release contains all v0.3 tests and new regression cases.

### Local end-to-end probe

```powershell
node src/cli.mjs probe
```

This starts a separate gateway with an empty temporary config, performs a real stdio handshake and invokes its three diagnostic tools. `hostVerified: false` is deliberate; this is not ChatGPT or Codex. To test existing enabled MCP connections only after reviewing all commands and the configuration, use `node src/cli.mjs probe --reviewed --config PATH`. That launches configured enabled servers; it invokes only the gateway diagnostics, not upstream tools. A failing enabled server yields a nonzero CLI exit status.

### Integration recipes

`node src/cli.mjs recipes` lists Blender, Unity, Unreal, Godot, Playwright, Filesystem, Git and custom profiles. These are configuration helpers, not bundled servers or verified live applications. Example `unity-settings.json`:

```json
{"transport":"http","url":"http://127.0.0.1:1234/mcp"}
```

Replace this illustrative address with the actual reviewed Unity MCP endpoint. Then run `node src/cli.mjs recipe-check unity unity-settings.json` followed by `node src/cli.mjs recipe-add unity unity-settings.json` if appropriate. The check does not contact an endpoint or run code. New entries are disabled and unapproved. Use the existing reviewed enable/discover/policy workflow. The dashboard includes a recipe preview and copies the reviewed entry to its disabled-server form.

### Verified local bundles

`verify-bundle DIRECTORY MANIFEST.json` and `stage-bundle ID DIRECTORY MANIFEST.json --reviewed` support an explicitly reviewed, dependency-free multi-file `.mjs` server bundle. Manifest format: `{"entry":"server.mjs","files":{"server.mjs":"EXACT_SHA256","lib/helper.mjs":"EXACT_SHA256"}}`. Replace placeholder digests with independently obtained exact lowercase SHA-256 values. Keep the manifest outside the bundle directory. All files must be declared, portable relative paths, at most 256 files, each at most 16 MiB and total at most 64 MiB. Symlinks and unsupported names are refused. The copied files are verified before startup. No dependency downloads, no publisher signature validation, no isolation. Files must still be trusted and installed by the local user. A local attacker able to modify the config or files is outside this boundary.

### Progress, cancellation and config changes

Calls receive independent upstream progress tokens. Downstream stdio and POST SSE progress is numeric, monotonic and capped; upstream messages are not forwarded as progress. Dashboard displays numeric progress while busy. Cancellation forwards a best-effort notification and closes the affected upstream connection; an external application may still finish the action. Never retry an uncertain write automatically. HTTP GET/SSE subscriptions, OAuth and modern 2026 protocol semantics remain unsupported. CLI sessions now check the exact configuration before discovery, calls and post-approval dispatch; changed or unreadable files stop the session. Dashboard status and approval requests also check it. This is not transactional revocation of an already dispatched action. Restart all clients after config changes.

### Portable source installation

Run `node scripts/portable-install.mjs` from an extracted and reviewed source ZIP. It copies the release into a new version-specific user directory and verifies each copied file, refusing to overwrite an existing installation or install inside its own source tree. An optional absolute destination may be passed. It does not change PATH, AI client configurations or system permissions. Node 22+ must already be installed. Windows execution still needs verification. A native GUI installer is not included.

## V0.5 — Offline npm staging, encrypted tokens, isolation preparation and install integrity

See [the implementation inventory](docs/CHANGELOG-0.5.md). The new functionality is available through the local CLI. The dashboard continues to support existing controls; the new CLI functions do not require a web UI.

### Review and stage a standalone npm archive

Obtain a trusted, exact-version `.tgz` through your normal package acquisition process, review its source and independently obtain the expected SHA-256. The gateway itself does not download packages. For a dependency-free package with a single explicit `.mjs` entry, run:

```text
node src/cli.mjs npm-inspect PACKAGE.tgz SHA256 PACKAGE_NAME EXACT_VERSION server.mjs
node src/cli.mjs npm-stage ID PACKAGE.tgz SHA256 PACKAGE_NAME EXACT_VERSION server.mjs --reviewed
```

The offline parser accepts only a bounded subset of regular ustar entries and directories. Archives with links, extended metadata headers, unsafe paths, external dependencies or embedded `node_modules` are refused. Lifecycle scripts are never executed. The staged configuration is disabled, with no approved tools. This does not install general npm dependency graphs, Python packages, or engine plugins; use the existing manually reviewed integration recipes for those.

### Encrypted HTTP bearer-token storage

For an existing disabled HTTP server, `vault-bind ID ABSOLUTE_VAULT_FILE` sets a file binding and clears prior tool policies. Supply a strong master passphrase via `ORIGEN_VAULT_PASSPHRASE` in the local host's protected environment; don't store it in config, client manifests or shell history. `vault-put ID` reads the token from redirected stdin (one printable non-whitespace token) and creates a new encrypted file. `vault-put ID --replace` rotates an existing bound token; `vault-check ID` verifies decryption without printing the token. `vault-unbind ID` removes the binding, clears approvals and retains the encrypted file. Use the same protected master environment when starting the Gateway. The credential is scoped to the exact server ID and URL, with a fresh salt/nonce and authenticated encryption. Never paste secrets into AI chat. This is a passphrase-protected file, not Windows Credential Manager, macOS Keychain or Linux Secret Service. Windows ACLs and host environment handling require local verification. No plaintext bearer is stored by these commands, but runtime memory, OS process access and upstream server behavior remain outside that claim.

### Optional Linux isolation

`isolation ID bubblewrap` configures a disabled, checksum-staged standalone Node bundle for an opt-in Bubblewrap profile. `/usr/bin/bwrap` and a system-installed Node runtime are required. The profile requests isolated namespaces, a cleared environment, read-only system and artifact mounts, a temporary home, and no shared host network. Missing dependencies, unsupported OS or invalid paths cause the requested launch to fail, rather than falling back to ordinary execution. This profile cannot control Blender/Unity sockets, and is not appropriate for those integrations. Use `isolation ID off` only after explicitly reviewing the consequences; it clears approvals. The profile command construction and missing-dependency failure have been tested, but actual Bubblewrap execution and containment have not. Do not treat this as production sandbox certification.

### Verify portable installation integrity

`node src/cli.mjs verify-install INSTALL_DIR [TRUSTED_MANIFEST.json]` checks inventory and reports changed, missing and unexpected files. Keep a known-good manifest from a trusted release separately if possible. The local manifest alone detects accidental change but is not independent evidence against local tampering. There is no publisher signature verification in this build.


## V0.6 — Readiness, reviewed import, saved audits and HTTP probe

See [the 60-change implementation inventory](docs/CHANGELOG-0.6.md). New CLI commands (from the source directory):

```sh
node src/cli.mjs readiness
node src/cli.mjs config-fingerprint
node src/cli.mjs client-readiness
node src/cli.mjs probe-http
node src/cli.mjs client-export codex ./origen-snippet.toml
node src/cli.mjs import-preview ./reviewed-client.json local
# Inspect the original source and preview; replace REVIEW_DIGEST with the returned value.
node src/cli.mjs import-apply ./reviewed-client.json REVIEW_DIGEST local --reviewed
node src/cli.mjs dependency-plan ./package.json ./package-lock.json
node src/cli.mjs audit-list
# Use a session name returned by audit-list.
node src/cli.mjs audit-report SESSION_NAME
```

All commands support `--config PATH` where appropriate. Client snippets are written to new files only; manually review and merge them using the intended client's documented setup. The bulk import previews and imports supported entries, skips conflicts and unsupported or credential-bearing configurations, and requires the same source, options and destination config snapshot as the reviewed preview. The source must be reviewed separately. Imports are disabled and have no tool permissions.

Readiness is not connectivity or security certification. The dependency command reads metadata only, and never installs dependencies. The HTTP probe creates its own ephemeral loopback server, uses built-in diagnostic tools, and does not test ChatGPT or configured upstreams. The dashboard now includes readiness and local saved-audit panels; the authenticated API is tested, but visual browser and actual host tests remain pending. Audit reports are metadata-only and not tamper-proof.

## V0.7 — Pending-work implementation

### Offline dependency staging (limited pure JavaScript profile)

Place the reviewed npm tarballs and a manifest in one directory. Example manifest shape:

```json
{
  "version": 1,
  "root": {"name": "example-mcp", "version": "1.0.0"},
  "entry": "server.mjs",
  "packages": [
    {"name": "example-mcp", "version": "1.0.0", "archive": "root.tgz", "sha256": "REPLACE_WITH_REAL_SHA256"},
    {"name": "@example/helper", "version": "1.2.0", "archive": "helper.tgz", "sha256": "REPLACE_WITH_REAL_SHA256"}
  ]
}
```

All runtime dependencies must use exact versions and fit a single flat tree (including transitive dependencies). No optional/peer/bundled/native dependencies, lifecycle scripts, embedded node_modules, arbitrary npm configuration or network fetches. Limits: 32 packages, 256 total files, 64 MiB total unpacked size; portable paths only. The root entry must be an existing `.mjs` file. The stage command installs the reviewed bytes into a new disabled MCP configuration; it never starts the code. Archive hashes are integrity checks, not publisher authentication. Review all package source and dependencies before enabling; Node runtime resolution and enabled code remain outside a security boundary.

```powershell
node src/cli.mjs dependency-inspect .\review.json
node src/cli.mjs dependency-stage my-mcp .\review.json REVIEW_DIGEST --reviewed
```

### Windows DPAPI credentials (host test pending)

For a disabled HTTP server, choose a new vault file and run `vault-bind ID PATH dpapi`. `vault-put ID` reads a token from redirected trusted stdin. `vault-check ID` decrypts without displaying it; `vault-put ID --replace` rotates it. No master passphrase is required for DPAPI mode. Windows CurrentUser DPAPI is not a credential manager or sandbox: other programs running as the same user can potentially access credentials. Do not reuse a passphrase vault file; select a new path. Linux/macOS refuse this provider. The actual Windows test is included in the suite and skipped elsewhere.

### Verify an actual AI host with a local receipt

Use a **new** config path, never your existing gateway config:

```powershell
node src/cli.mjs host-proof-init --config .\host-proof.json
node src/cli.mjs client-config codex --config .\host-proof.json
```

For ChatGPT Desktop, extract the local plugin and use its supported local plugin registration flow if available in your account. For the proof test only, append `--config` and the absolute path of this isolated config as separate arguments in the copied plugin's `mcp.json` server args. Restart/reload the plugin according to the host's documented workflow. Ask the intended client to call `origen_host_proof` once and display the returned receipt ID. Then check it locally:

```powershell
node src/cli.mjs host-proof-check RECEIPT_ID --config .\host-proof.json
```

The receipt confirms that a local MCP tool was executed using that proof config; it cannot cryptographically attest that ChatGPT was the caller. Verify the actual host's tool trace yourself. A second call is refused. Use a fresh filename for each test. The host can only expose tools allowed by its own product and account configuration. No platform restriction is bypassed.

### Native Windows installer build source

The Inno Setup source is at `scripts/windows/origen.iss`. With a trusted existing `ISCC.exe`, compile on Windows using `scripts/windows/build.ps1 -Compiler 'C:\path\to\ISCC.exe'`. It installs source files per user; it does not install Node, modify PATH or AI client configurations, or run software after install. The installer source was not compiled here. The portable npm/source packages remain available. Do not distribute an untested installer as a verified release.

## V0.8.0: isolated local host proof kit

To verify a **supported** ChatGPT Desktop or other compatible local plugin host, first extract the source on that same PC. In PowerShell, from the source folder:

```powershell
node src/cli.mjs probe
node src/cli.mjs host-kit "$HOME\origen-host-proof-v08"
```

Use a new directory; the command refuses to overwrite existing files. The JSON output lists `pluginDirectory`, `config`, and `receipt`. If your desktop host exposes a supported local-plugin installation/import mechanism, load the generated `origen-mcp-proof` directory (or package that directory alone if the host requires a ZIP). This machine-specific proof plugin has an explicit empty configuration and does not connect to Blender, Unity or any other upstream server. It is distinct from the normal Origen MCP plugin. Do not upload its local paths/configuration to a public registry.

In the intended chat mode, request: “Call `origen_host_proof` using the actual tool. Return the exact `receiptId`.” Then on the same PC run:

```powershell
node src/cli.mjs host-proof-check REPLACE_WITH_RECEIPT_ID --config "$HOME\origen-host-proof-v08\proof-config.json"
```

A matching local receipt confirms a tool call to this proof session, not cryptographic host identity or subscription entitlement. If your desktop host cannot load local MCP plugins in Chat Mode, stop and record that limitation. Do not bypass product restrictions. Only after the proof passes should you configure the normal gateway and reviewed upstream servers. Existing settings are not changed by the proof kit.

Additional validation commands (source checkout):

```sh
npm test
npm run test:protocol
npm run test:stability
npm run test:isolation
```

The first three use synthetic local processes; the last requires installed Linux Bubblewrap and a system-installed Node runtime, and prints `skipped` when prerequisites are absent. A skipped test is not a containment pass. See `docs/CHANGELOG-0.8.md` and `docs/RELEASE_PLAN.md` for release limitations. No remote CI or real ChatGPT/engine execution is claimed.

## V0.9.0: integration diagnostics and local release gate

Run `npm run release:check` to collect bounded local regression, manifest, stdio, HTTP, protocol, stability and isolation checks in JSON. Skipped checks are not certified. Production readiness remains false until external gates are independently verified.

For an already reviewed and enabled MCP server, `node src/cli.mjs integration-check SERVER_ID --reviewed --config PATH` connects only to that server and lists its tool schemas. It reports unsupported schema reasons, protocol and counts. It does not issue upstream `tools/call` requests or change configuration. **Starting an upstream server runs its reviewed code**, so this is not a sandbox or a guarantee of no side effects. Never run against an untrusted server or live sensitive project. Use disposable local projects for actual Blender/Unity tests.

The input validator now supports bounded `allOf`, `anyOf`, `oneOf`, `not` composition and exact decimal multiple checks on parsed JavaScript numbers. Unsupported keywords (including `$ref`, `pattern`, `format`) remain quarantined, including when nested in a composition. This is a subset of JSON Schema, not full 2020-12 conformance. The supported MCP protocol versions remain 2024-11-05 through 2025-11-25; SDK v2 / 2026 protocol migration is not completed.

See [release gates](docs/RELEASE_PLAN.md) for outstanding tasks and [host verification](docs/HOST_VERIFICATION.md) for the remaining real-machine checks.

## V0.10.0: protocol boundary and evidence hardening

HTTP and stdio now reject malformed request envelopes and require a protocol version before initialization. HTTP rejects invalid UTF-8 rather than repairing malformed inputs; its JSON content-type matching is case insensitive. Internal HTTP request failures return a bounded JSON-RPC error with the original request ID. Oversized replies and excessive queued transport output are limited. Invalid discovery cursors quarantine the affected catalog.

`npm run release:check` distinguishes failed, skipped, partial and passing checks. A zero exit status does not establish complete release verification: inspect `noLocalFailures`, `localChecksPassed`, and `allLocalChecksExecuted` separately. Production readiness remains false. The official SDK registry retry still failed; supported protocol versions have not changed. See `docs/CHANGELOG-0.10.md`.

### V0.11.0 — restricted offline dependency installation

See [Dependency installation](docs/DEPENDENCY_INSTALLATION.md) for reviewed lockfile-based npm staging, the separate Python wheelhouse tool, and the optional SDK v2 legacy interoperability probe. No online package installation or automatic third-party launch. The official SDK remains optional and is not the gateway runtime.

```sh
npm run test:wheelhouse
npm run test:sdk
```

### V0.12.0 — Personal Unity local agent foundation

Opt in to a specific Unity project from the local CLI (`project-bind ROOT read --reviewed`). Five bounded workspace tools (four in read mode), one-time approved source edits, stale-hash rejection, local backups and guarded recovery. See [Unity local agent guide](docs/UNITY_LOCAL_AGENT.md). Default access remains disabled. No arbitrary terminal tool or claim of complete OS containment; actual ChatGPT and Unity host verification remains pending.

### V0.13.0 — Controlled Execution Engine

Local-only opt-in command recipes, with a fixed executable, exact arguments, project binding, SHA-256 verification, per-run dashboard approval, bounded output and timeout. The gateway exposes `origen_execution_list` and `origen_execution_run` only after recipes are registered. No general shell or OS sandbox is provided. See [Controlled execution](docs/CONTROLLED_EXECUTION.md) for setup, risk boundaries and actual tested behavior.

### V0.14.0 — Transparent bidirectional MCP bridge

Direct discovery remains the default. Approved upstream tool definitions retain their full descriptions and supported schemas; valid tool results and RPC errors retain original semantic JSON rather than being summarized. Progress text is now forwarded within explicit bounds. Review and re-pin tools with additional metadata after updating; simple legacy pins remain valid. See [transparent passthrough contract](docs/TRANSPARENT_PASSTHROUGH.md) for exceptions, security considerations, and migration. Real ChatGPT Desktop and game-engine testing is still required.

### 0.15.0: project intelligence and continuation

Bounded live source inventory, literal source search, original PNG image retrieval, and locally approved persistent task checkpoints. See [project continuation](docs/PROJECT_CONTINUATION.md) and [changelog](docs/CHANGELOG-0.15.md). Checkpoints are unverified notes, not autonomous tasks. No silent rewriting of upstream results. Real game engine and ChatGPT host verification remains pending.

### 0.16.0: engine coordination and error feedback

With a locally bound project, `origen_engine_inspect` returns a selected enabled server's approved original tool definitions and connection diagnostics. `origen_engine_preflight` checks up to eight proposed engine calls without dispatching any of them. Execute each actual tool individually to preserve original results and local approval checks. See [engine coordination](docs/ENGINE_COORDINATION.md). This is tested against synthetic engine servers, not real game editors or ChatGPT.

## V0.17 — opt-in execution tracking

After binding a project, enable metadata-only upstream call receipts with `node src/cli.mjs journal-mode on --reviewed`, then restart clients. Read with `journal-list`, `journal-read ID`, or the corresponding MCP operation tools. Interrupted calls are never replayed automatically. The original MCP result remains unchanged. See [execution recovery](docs/EXECUTION_RECOVERY.md) for limitations and status meanings.

## 0.18 visual feedback

See [Visual feedback](docs/VISUAL_FEEDBACK.md) for exact PNG snapshot handoff and the optional Unity capture example. No real Unity or ChatGPT capture has been verified.

## V0.19 desktop bridge diagnostic

`node src/cli.mjs bridge-kit NEW_DIRECTORY` generates an isolated local plugin with a single pinned synthetic downstream MCP server. `node src/cli.mjs bridge-check DIRECTORY RECEIPT_ID` checks the one-time downstream receipt. The user must separately verify the actual ChatGPT thread and tool trace. See [Windows and desktop connection gate](docs/DESKTOP_BRIDGE_CHECK.md). No game project is touched, no host installation automated, and no API key required for the local kit itself.

## V0.20 protocol compatibility

See [Protocol compatibility](docs/PROTOCOL_COMPATIBILITY.md) for locally approved resource/prompt forwarding, local schema references, metadata allowlists and extended call timeouts. This is a partial legacy MCP upgrade, not full MCP compliance or a verified ChatGPT host connection.

### V0.21 compatibility batch
Optional same-owner HTTP sessions, legacy SSE tool-change notifications, reviewed native completion requests and tool-only completion/template fallbacks, and exact approved code patches. See [transport, patch and completion guide](docs/TRANSPORT_PATCH_COMPLETION.md). Ordinary Chat Mode and actual Windows/Unity compatibility remain host-test gates.

### V0.22 resource notifications

Explicitly reviewed stdio resources can now be subscribed to using legacy MCP `resources/subscribe` and `resources/unsubscribe`. Native stdio and single-session HTTP with `--notifications` support resource updates; HTTP requires an open authenticated GET SSE stream. Resource and prompt catalog changes are forwarded from eligible stdio servers. No automatic replay after reconnect. See [resource notification guide](docs/RESOURCE_NOTIFICATIONS.md).

## V0.23: reviewed dynamic execution

See [reviewed dynamic execution](docs/REVIEWED_DYNAMIC_EXECUTION.md). Fixed recipes remain fixed; a local operator may explicitly opt in to dynamic argument suffixes with fresh approval of the entire invocation. Captured bytes are returned as UTF-8 or base64. This is not OS containment.

## V0.24: long-running requests and project root discovery

Optional `limits.maxTotalTimeoutMs` enables progress-reset idle timeouts for upstream tool calls, with an absolute cap of at most 15 minutes. Legacy stdio upstreams can opt in to `roots/list` using `share-project-root ID on --reviewed` after binding a project. See [long-running requests and local root discovery](docs/LONG_RUNNING_REQUESTS.md). Neither feature changes host limits or provides an OS sandbox.

## V0.25 combined compatibility preview

See [Advanced compatibility](docs/ADVANCED_COMPATIBILITY.md) for opt-in legacy host callbacks, original-byte artifact chunks, modern 2026 core protocol, Tasks and form-continuation adapters, and reviewed OAuth acquisition. This is a local preview, not full MCP conformance or verified ChatGPT/Unity/Windows compatibility. Legacy is the default; local approval and existing safety limits remain enforced.

### V0.26 — Credential lifecycle and restart recovery

See [Credential and task recovery guide](docs/CREDENTIALS_TASK_RECOVERY.md). Optional, explicitly reviewed OAuth refresh rotation using an encrypted passphrase bundle and persistent task receipts are now supported. The bounded schema validator supports tuple and dependency keywords; unsupported vocabularies remain quarantined. No automatic refresh, task replay, or full SDK conformance. Actual Windows and ChatGPT/Unity host tests remain release blockers.

## V0.27 — Partial-capability upgrade

See [Partial capability upgrade](docs/PARTIAL_CAPABILITY_UPGRADE.md): bounded unevaluated-schema support, optional reviewed Python 2020-12 fallback, native modern task and form control, guarded pre-dispatch automatic OAuth rotation, local resource admission and POSIX group cleanup. Existing defaults and approvals remain intact. Not complete protocol conformance or OS isolation.

### V0.28: advanced input and process limits

See [the reviewed advanced capability guide](docs/REMAINING_CAPABILITIES.md). Advanced callbacks, modern input modes, OAuth discovery/registration, Linux kernel per-process limits and an experimental Windows Job launcher are opt-in. No unrestricted fallback, no automatic sampled tool execution, and no claim of full MCP conformance. Native Windows and real ChatGPT/game engine verification remain mandatory.

### V0.29 shared validation and release checks
See [Validation and release gates](docs/VALIDATION_AND_RELEASE_GATES.md) for callback/task schema validation, uncertain task-update protection and native/Python evidence. Actual ChatGPT–Unity connectivity, complete SDK conformance and Windows security isolation remain unverified.

### V0.31: managed Windows Sandbox and consistent validation

See [managed sandbox and validation](docs/MANAGED_SANDBOX_AND_VALIDATION.md). Owner-reviewed `sandbox-run` automates the new Windows Sandbox CLI lifecycle for a staged job, with a unique ID, no host fallback and explicit result collection. Native Windows launch remains unverified. Configured Draft 2020-12 backend is authoritative for pinned tool inputs; modern HTTP tool progress streams through SSE. Full protocol/SDK conformance and live host-process filesystem/network confinement remain pending.
