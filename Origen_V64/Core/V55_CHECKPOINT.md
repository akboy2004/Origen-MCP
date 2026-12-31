# Origen MCP V55 · private development checkpoint

**28 December 2026** · Gateway core 0.34.0 · Separate local test profile · No public deployment

## Start

Extract the entire ZIP into a stable, private folder. Read START_HERE.md in the outer folder. Use Node.js 22 or later. On Windows, close the client, run CONNECT.cmd and press 1. Restart Codex or a compatible desktop client. Ask for `origen_ping` and `origen_preview_sample`. Expect a connected reply and an orange bollard. The image is a fixed Blender render, never a live screenshot.

The Linux/macOS equivalent is `node connect.mjs` from the Core directory. For noninteractive operation use exactly one command below. Install, remove and interactive pairing change the current user's local configuration only when explicitly selected. Keep that config, backups and exported paths private.

| Command | Effect |
|---|---|
| `node connect.mjs check` | Verify package members, eight transport combinations, ping, empty editor list and exact packaged PNG. No app registration. |
| `node connect.mjs install` | Add one managed block in CODEX_HOME/config.toml or ~/.codex/config.toml. The default entry is named origen-v55. |
| `node connect.mjs remove` | Remove an intact final managed block. Existing settings are backed up first. Restart the client. |
| `node connect.mjs desktop` | Print STDIO name, absolute Node path and one argument for manual setup. |
| `node connect.mjs export` | Create a new private folder with Codex, Claude, VS Code, Cursor and generic snippets. |
| `node connect.mjs pair` | Select one explicit loopback port and review one eligible read-only diagnostic tool. This can be the first setup action. |
| `node connect.mjs remote` | Show existing remote profile requirements and, if valid, the configured /mcp address. Does not contact the provider. |

For web and mobile use the [ChatGPT Plugins page](https://chatgpt.com/plugins) with a supported existing connection. Follow the official [connection instructions](https://developers.openai.com/plugins/deploy/connect-chatgpt) for an approved HTTPS endpoint or an available Secure MCP Tunnel. Check the [local client settings](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) for desktop compatibility. Account and workspace availability vary. No service, tunnel, account enrollment or cloud registration is created by this ZIP.

## Installation boundaries

- The local wizard tests an empty diagnostic profile. No external API, package download, cloud credential, project binding, editor startup or model call is needed. Transport probes use ephemeral local loopback listeners. The registered default command uses stdio.
- On Windows the launcher uses the standard Node location or the installed PATH. Use a trusted account, Node installation and folder. Windows permissions are checked read-only using Windows PowerShell. If unavailable, use manual setup. The script does not relax ACLs. The Windows launcher and ACL path still require an actual Windows test.
- Existing TOML must be valid. The installer uses a conservative marker check, a local installer lock, a backup and a final byte comparison. It refuses conflicting names, links, some complex TOML constructs, changed or relocated blocks and concurrent changes detected before replacement. Close other config writers. A concurrent external write in the final replacement window remains possible. Backups may contain secrets. Never send those files to support. If registration fails, inspect the original and backup locally. Avoid blindly restoring old credentials or permissions.
- Keep the installation in place. If the client reformats the entry or inserts settings after the marker, review the exact entry manually. Do not delete unrelated client settings. If you used another client's exported snippet, remove it in that client. Disconnect does not revoke separate cloud accounts.
- Option 6 contacts only the selected `http://127.0.0.1:PORT/mcp` with no automatic port search. It lists eligible diagnostics with an explicit read-only hint, supported empty input and known names. A single tool is pinned in the registered arguments after a second discovery. Existing pairings must be removed before switching. No token, raw path, command or argument substitution is allowed. A changed declaration hides the route. Tool hints and metadata pins cannot establish that a local program is trustworthy. Use only a trusted listener. The client may see its diagnostic output. Blender's raw addon socket, stdio and authenticated endpoints need their original adapters.
- The advanced gateway, OAuth bridge and managed provider host remain separate opt-in profiles. See V52_GUIDE.md for setup, approval and revocation. The default client cannot run batches, shell commands or project edits. The V52 launcher and data in old reports are preserved for compatibility.

## Chaining and recovery

For an isolated, bound test project and explicitly enabled reviewed batches, a step may include a bindings list. For example, include this field in step 2 together with its server, route, expectedFingerprint and arguments. The example expects the first step to return `structuredContent.objectId` as a number. The target arguments must already contain a schema-valid numeric placeholder such as `{"value":{"id":1}}`.

```json
{"bindings":[{"fromStep":1,"source":["objectId"],"target":["value","id"]}]}
```

Paths start at a prior structuredContent object and the current arguments object. Step numbers start at 1. Array indices are decimal strings starting at 0. Only bounded strings, booleans or finite numbers of the same type may replace an existing scalar. Text blocks, raw images, executable expressions and object copies are excluded. Preflight checks the placeholders, paths and routes without issuing tools/call. Up to eight steps with up to eight bindings each. A local reviewer first approves the plan. The gateway revalidates resolved arguments, requests fresh review of those exact values and keeps each tool's own edit approval. Inspect output-derived values as untrusted data, especially if a tool interprets them as code. A denial, timeout, partial receipt, ambiguity or cancellation can leave earlier changes in place. Inspect the editor before any new action.

The execution journal requires explicit opt-in and a bound project. It validates receipt fields, canonical timestamps, start/end order and metadata. An interrupted start is retained. Orphan completions mark the listing partial. Automatic replay stays off. This journal does not establish what the user saw or guarantee whole-project recovery.

## Reproduce the evidence

Run from Core in a clean extraction. Put all logs and outputs outside the package. The local manifest detects byte drift. It is not a publisher signature.

- `node --test checks52.test.mjs checks55.test.mjs` uses Git and loopback fixtures.
- `node --test --test-concurrency=2 tests/*.test.mjs` runs inside Core/origen-mcp. For rootless Linux, set ORIGEN_PRLIMIT_SHA256 only from a reviewed system binary record where required. `node scripts/soak.mjs 5000` uses synthetic servers.
- `python -B -m unittest discover -v` runs inherited and new Python tests in the fixture environment. Historical SDK fixture 1.29.0 is isolated from the live owner bridge version gate. `python v52_check.py` reports the owner bridge prerequisites separately.
- `python -B codex_acceptance.py` uses the installed Codex CLI app-server to discover tools in a temporary home. It then calls the registered command through the Python MCP SDK and verifies the returned image bytes. No model turn. Tested with Linux CLI 0.172.0-alpha.2 and Python MCP 1.29.0.
- `node blender_acceptance.mjs --check ABSOLUTE_BLENDER_PATH REVIEWED_SHA256` runs three fixed test actions in a fresh background process. The fixture simulates operator approvals. It moves an object, changes the paint and restores both properties. The three actual PNG frames and decoded pixel hashes are recorded in the evidence and report. This checks property restoration, not Blender's Undo stack.
- `python -B fit_bollard.py --blender ABSOLUTE_BLENDER_PATH --binary-sha256 REVIEWED_SHA256 --output NEW_ABSOLUTE_DIRECTORY` creates a synthetic reference and two editable models. Optional `--reference PRIVATE.png` requires a centered, front orthographic 512×512 RGBA capture with a 1.25 m field, transparent background, foot touching the bottom, an unobstructed upright and two white bands. The script fits height, diameter and band width only. It keeps the original unless RGB error improves and alpha error does not increase. Use a trusted, independently reviewed Blender installation. The included evidence/V55/bollard.blend is the selected editable model.
- Open evidence/V55/review.html offline to compare the render sets. Actual image captures came from Blender. The original game, Windows editor, live account and production servers were untouched.

## Checkpoint and remaining gates

The base archive was the hash-verified V52 private package. The V53 and V54 ZIPs from earlier runs were absent from saved files. V55 reimplements the recorded completion checks, crash handling and reviewed output chaining. This build does not establish source identity with those two checkpoints. Reconcile any recovered source before discarding it.

| Area | Current evidence | Remaining work |
|---|---|---|
| Connection | Clean install, repeat, export, remove, Codex discovery, Python SDK calls | Live ChatGPT desktop and mobile, other named hosts, second PC and friend enrollment |
| Editor | Actual background Blender material and position round trip, geometric fit, image return | User's interactive Blender addon, Unity and Unreal edits, native Undo, MetaHuman fitting, real asset ingestion |
| Long jobs | Chaining, pin drift, denial, cancellation, process exit, synthetic reconnects | Multi-engine crash reconciliation, production workloads, token measurements and long-duration tests |
| Remote | Existing connector returned -32603 twice. Owner prerequisites blocked here | FastMCP 4.2.9, stable MCP 1.30+ 1.x and private operator state. Verify live OAuth, renewal, MFA, revoke, failover and image delivery |
| Platform | Linux regression and fixture checks | Windows launcher, ACL, DPAPI, Job Object, Sandbox, signed installer, startup, browser, Tk GUI, real alerts and low-end host benchmark |

**Next private pass** should start from this archive after checking saved files for newer builds. Prioritize the Windows installer and client acceptance on a compatible test host. Keep the private original, gates and separate project boundaries intact. Do not enable public hosting or run unreviewed editor actions. See V55_RESULTS.json for measured results and test environment limitations.
