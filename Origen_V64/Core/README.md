# Origen MCP V63 private candidate

Start with [the setup guide](../START_HERE.md) and [V62 evidence](../V62_AUDIT.md). The desktop profile uses desktop63.mjs. Older sections below are historical.

# Origen MCP V60 private build

Start with [the outer setup guide](../START_HERE.md). The included desktop profile uses desktop60.mjs. Older instructions below are historical.

# Origen MCP V56 | Private desktop build

Use the outer CONNECT.cmd. See the [setup and editor guide](V56_CHECKPOINT.md), [measured results](V56_RESULTS.json) and [Blender model preview](evidence/V56/local_mesh.png). The older sections below describe earlier versions.

# Origen MCP V55 · private test build

Start with [V55_CHECKPOINT.md](V55_CHECKPOINT.md), [V55_RESULTS.json](V55_RESULTS.json) and the [offline comparison](evidence/V55/review.html). The outer CONNECT.cmd starts the local setup menu. Reports below are historical.

# Origen MCP 0.34.0 and Hardened V52

Local staging only. Public deployment remains blocked. Read [V52_GUIDE.md](V52_GUIDE.md) and [V52_RESULTS.json](V52_RESULTS.json) first. Earlier reports below are historical.

# V48 — bounded acceptance and archive hardening

See [V48_ACCEPTANCE.md](V48_ACCEPTANCE.md). Staging only. Full regression and real host verification remain open.

# V47 — fresh-session failover and Windows fixture

See [V47_REMAINING_INTEGRATION.md](V47_REMAINING_INTEGRATION.md). 18 new local tests and 113 selected regression executions passed; full discovery timed out. Real provider, Apps rendering, Windows isolation and public failover remain open. No production settings changed.

# V46 — Strict managed integration and actual local SDK acceptance

Start with [V46_CONSOLIDATED_INTEGRATION.md](V46_CONSOLIDATED_INTEGRATION.md). This is a consolidated local staging candidate based on V45, not a public upgrade. Verify the archive and use a separate test directory. Existing V1 remains authoritative. Do not tunnel the loopback fixture.

# V37 — reviewed connectivity recovery and local alerts

See [V37_CONNECTIVITY_AND_ALERTS.md](V37_CONNECTIVITY_AND_ALERTS.md). Local candidate only, no live public activation or production approval. 26 new and 121 targeted inherited tests passed.

# V36 — secure interactive MCP candidate

See [V36_SECURE_INTERACTIONS.md](V36_SECURE_INTERACTIONS.md). Opt-in reviewed callback policy, sampling request budgets, form review and App resource preflight. 19 new and 146 targeted inherited tests passed; no live SDK, browser or public activation verified.

# V32 — Staged defense gateway

See [V32_DEFENSE.md](V32_DEFENSE.md). Configurable admission budgets, local pause, bounded privacy-conscious security event reporting. 12 new tests and 119 targeted inherited test executions passed. No public activation or production approval.

# V31 — Safe local integration

See [V31_APPROVAL_AND_SAFE_INTEGRATION.md](V31_APPROVAL_AND_SAFE_INTEGRATION.md). Read-only local overview and offline native payload check added; no security-sensitive changes activated. 12 new and 84 targeted inherited tests passed. Public release not approved.

# V30 — Unified host and task mutation candidate

See [V30_INTEGRATION.md](V30_INTEGRATION.md). 12 new and 136 distinct inherited targeted tests passed. Full discovery timed out; real Windows, SDK, OAuth and public release gates remain open. Do not replace the working V1.

# V19 — Local operations

See [V19_OPERATIONS.md](V19_OPERATIONS.md). Optional local HTTP process supervision, crash recovery, live terminal monitoring and reviewed Windows logon startup. No auto activation or changes to the working gateway. All previous release gates remain.

# V17 — Host SDK acceptance

Start with [V17_SDK_ACCEPTANCE.md](V17_SDK_ACCEPTANCE.md). Use a separate directory and the existing gateway interpreter. No automatic update; the working V1 remains authoritative.

# V16 — Side-by-side host preparation

Start with [V16_HOST_INTEGRATION.md](V16_HOST_INTEGRATION.md). Do not overwrite the working server. V15 evidence remains historical; 8 new staging tests passed.

# Origen Personal Server — Hardened v3

An incremental patch of `Origen_Personal_Server_Free_Hardened_v2.zip`, not a replacement OAuth server. Four original Blender inspection tools are preserved. No paid service, cloud provisioning, firewall change, external penetration testing, or installation was performed. Local Python and existing dependencies are required. Existing electricity, internet and domain costs are excluded.

## Read the security review first

`SECURITY_REVIEW.md` records four audit passes, confirmed source-level findings, patches, test scope and unresolved release gates. This package is **not approved for public exposure**. `model_server.py`, actual OAuth settings and the real FastMCP/MCP environment are absent from the audit. Windows and real Blender integration remain untested. Never treat a passed mock test or anonymous HTTP probe as an OAuth security certification.

## Windows installation (local only)

1. Save Blender work. Extract ZIP to a new folder. Keep your original project and all configuration untouched. The existing target folder was previously identified as `D:\OrigenMCP\oauth-test`; verify this on your machine.
2. Back up the existing `professional_server.py` and any other files of the same name before copying. Copy the Python files from this ZIP alongside your existing `model_server.py`. Do not copy or regenerate secrets; do not replace `model_server.py` or `.env`. Do not install a second gateway.
3. Use the existing activated Python/uv environment with its reviewed versions, Python 3.11+ and jsonschema/referencing. The original adapter used FastMCP 4.2.9 and the pinned `mcp-for-blender@2.6.5`. The upstream cache must already contain its reviewed dependencies. This patch does not automatically install or update packages.
4. If uvx is not at the original `%USERPROFILE%\.local\bin\uvx.exe`, set its trusted absolute path explicitly. Optional digest pinning detects changes to that binary; set the expected digest from an independently reviewed copy. A digest does not verify package dependencies or prevent all local replacement races.

```powershell
Set-Location 'D:\OrigenMCP\oauth-test'
# Only if uvx is installed at a different reviewed location:
# $env:ORIGEN_UVX_PATH = 'C:\absolute\reviewed\path\uvx.exe'
# Required: $env:ORIGEN_UVX_SHA256 = '<independently verified 64-character SHA256>'
python .\personal_host.py doctor
python -m unittest -v
```

If doctor reports missing dependencies, fix the existing environment manually using reviewed sources. No automatic fallback to a different executable or online package resolution is provided. The conservative schema profile rejects some otherwise legitimate complex schemas (nested dialects, identifiers, non-pointer/dynamic references); review actual upstream schemas before promoting this patch. The validation subprocess is not a sandbox. SDK transport may already have parsed large messages before these checks.

5. With the correct original OAuth environment, and only if no other process is using port 8767:

```powershell
python .\personal_host.py start
```

The launcher refuses to stop an existing process. The adapter binds to `127.0.0.1:8767`; keep it on loopback. Do not expose a router port or unauthenticated Blender socket. From a second terminal:

```powershell
python .\personal_host.py check
python .\security_probe.py
```

`check` is only a preliminary anonymous initialize denial check. `security_probe.py` requires a 401 with a leading Bearer challenge for ten anonymous/invalid-token cases. It does not use real credentials or real tool names in tool calls. A failed probe needs diagnosis; do not relax authentication to pass it. Even a passing probe sets `public_release_approved: false`.

6. Complete the release checklist in `SECURITY_REVIEW.md` with the actual gateway and authorized clients before enabling any public tunnel. For a stable HTTPS hostname on Cloudflare Free, an existing domain can be reused; no domain purchase or paid plan is required by this patch. Quick Tunnel is temporary and unsuitable for a stable OAuth issuer. No tunnel is started automatically.

## Defaults and tradeoffs

- 4 admitted operations (active + queued), 60 admissions per rolling minute, 15 seconds to acquire the shared lock, 60 seconds overall cooperative timeout. These are process-local adapter limits, not gateway-wide, distributed, per-user or hard OS-level request limits. A real SDK cleanup may take longer.
- 256 KB schema, 32 KB arguments, bounded JSON depth/nodes, 8-second worker validation deadline, 24 MiB serialized result cap. On Linux, worker address space and CPU limits are also set; equivalent Windows job-object limits are not implemented. The validator subprocess is killed on tested timeout/cancellation paths. Normal schema validation costs an extra process launch.
- Four existing tool names and their input signatures retained, including view/image feedback and structured results. No new privileges, shell tools or unrestricted forwarding. Actual upstream contract compatibility requires a Windows smoke test.
- Upstream stderr is discarded to avoid accidentally exposing sensitive output; troubleshooting detail is reduced. SDK and base gateway logging still need independent review. Treat tool data and descriptions as untrusted, not instructions.
- Offline uv with no persistent config discovery, fixed package pin, local administrator-selected executable. Neither offline mode nor a package pin is a sandbox or a complete supply-chain guarantee.

## Rollback

Stop only the foreground server process you started, after saving your work. Restore backed-up files from the original project. Keep `.env`, `model_server.py`, Blender data and the original ZIP untouched. Remove only newly copied files that did not previously exist. Start the previous known-good local configuration. Do not restart public connectivity until the review gates pass.

## Verification

`TEST_RESULTS.txt` is actual test output. `SHA256SUMS.txt` is an integrity manifest, not a signature. All automated tests are offline unit, mock integration, synthetic stress or loopback fixture tests. No external systems were attacked. The Linux build environment lacked real FastMCP, MCP and Blender. `test_adapter_contract.py` uses explicit fake modules to check the adapter contract and authorization order, not the actual OAuth implementation.

## v4 output fidelity update
See RELEASE_GATE.md for current evidence and blockers. This adds native output fidelity, structured-content text fallback, explicit safe MCP errors, and authorization rechecks before returning data. Original v3 instructions still apply; install `result_fidelity.py` alongside `professional_server.py` and existing helper modules. Run the tests first. The upstream gateway and real SDK are not included, so use staging only.

## v5 update
See `V5_CHANGES.md` for independent per-tool policy and local release checker. Previous release blockers still apply.

## v6 update
Read `V6_CHANGES.md` first. Adds the immediate pre-execution owner check and local OAuth discovery verifier. All v5 release gates remain. Keep deployment local until actual base gateway and dependency environment have been reviewed. The test and checksum files are local evidence, not signed security certification.

## v7 update
Read `V7_CHANGES.md` for the local `standard` and opt-in `detailed` profiles. Copy `workload_profile.py` alongside the updated existing adapter/helper files. Do not replace base gateway files. The standard budget remains the default, and unsupported image sizes/scene limits now produce explicit errors instead of silent clamping. The detailed profile permits requests up to 4096 pixels and 500 items, subject to the real upstream and client limits. The original native output remains unchanged; equivalent JSON fallback duplication is avoided. All previous release gates remain open.

## v8 update
Read `V8_CHANGES.md`. V8 adds an independent, opt-in universal routing foundation and reviewed SDK connector factories; it does not auto-register any tool or replace the original gateway. Existing V7 adapter/helper code remains unchanged. V8 uses request-scoped authorization supplied by the actual host. Public deployment remains blocked. SDK compatibility tests use mocks; no SDK packages were installed.

## v9 update
Read `V9_CHANGES.md` first. Adds opt-in resource/prompt/template routing, reported capability access and same-task scoped session reuse without modifying V8 Python files. No public release approval; real SDK and original gateway integration remain pending.

## v10 update
Read `V10_CHANGES.md` and `WINDOWS_ISOLATION.md`. Adds a trusted-host authorization policy and optional legacy session bindings. Existing V9 code remains unchanged. The new module is opt-in and does not replace the real OAuth verifier or install middleware. Full offline regression: 154 tests. Real OAuth, OS isolation and Windows/SDK deployment remain release blockers.

## V11 optional persistent router

See [V11_CHANGES.md](V11_CHANGES.md) for opt-in connection reuse, discovery caching, native result parity, safe reconnect-on-next-request, health counters and the exact verification limitations. The existing V10 router remains unchanged; this module is not activated automatically. Do not enable it on the running host until the actual SDK and OAuth integration are reviewed and tested.

## V12 local MCP manager

See [V12_CHANGES.md](V12_CHANGES.md). Adds a local configuration preview, explicit approval, safe route construction, receipt backup/rollback, explicit connection probe and offline status dashboard. Example files contain placeholders only. Existing V11 Python files remain unchanged. No automatic startup, network management listener, or public release approval.

## V13 integration foundation
See V13_CHANGES.md for the integrated trusted host dispatch and opt-in local-only STDIO tools bridge. No public listener is added. Existing gateway remains unchanged; real OAuth and wire verification pending. Do not expose local-process trust via network forwarding.

## V14 compatibility-first update
Read V14_COMPATIBILITY.md before use. The exact V1 ZIP is included for recovery; optional native local STDIO launcher is separate and is not a remote authentication boundary. Public deployment still blocked.

## V15 acceptance package
See `V15_ACCEPTANCE.md` for fresh full regression evidence, new local wire fixtures and safe host readiness/native-result comparison commands. All previous Python files remain unchanged. V15 is a validation package; no production approval and no automatic upgrade.

## V20 live desktop dashboard and encrypted vault
See [V20_OPERATIONS.md](V20_OPERATIONS.md). Optional local Tk dashboard, authenticated encrypted credential storage and one-approved-server vault integration helper. No existing Python files changed, no new remote admin surface, no automatic installation or migration. Windows ACL/GUI, real SDK and OAuth acceptance still required.

## V21 — Durable asynchronous operations
See [V21_DURABLE_TASKS.md](V21_DURABLE_TASKS.md). Optional encrypted job storage and trusted-host submit/status/result/cancel API. Normal MCP calls unchanged. No public deployment approval or MCP Tasks wire integration.

## V22 connectivity
Read V22_CONNECTIVITY.md for local-only Cloudflare named configuration generation and Quick Tunnel/Tailscale Serve/Funnel plan previews. No tunnel is started or published; actual OAuth/host release gates remain mandatory.

## V23 optional isolated Python jobs
See `V23_ISOLATION.md` for locally reviewed Windows Sandbox staging and Linux rootless Podman preview. No existing MCP command, live editor, or transport is changed. This is not an installed/verified host sandbox and does not approve public code execution. No paid dependency or automatic upgrade.

## V24–V27 consolidated candidate
See [V27_COMPLETION_REPORT.md](V27_COMPLETION_REPORT.md) for added callback bridge, signed-token verifier, local desktop controls, Apps resource forwarding, separate SDK 2.x adapter, actual test evidence and remaining release blockers. This is not a replacement for the currently working server. No public deployment approval.

# V28 — Scoped protocol extensions
See [V28_PROTOCOL_EXTENSIONS.md](V28_PROTOCOL_EXTENSIONS.md). Optional reviewed host bridge for 2026 Tasks and exact resource subscriptions. Existing V27 and V1 behavior unchanged. Actual SDK/host integration, cross-session remote task persistence and public deployment remain open. 14 new and 142 targeted inherited tests passed.

## V29 additive candidate
See `V29_RECOVERY_AND_AUTH.md` for cross-session read-only task recovery and strict optional RFC 7662 introspection. Existing normal MCP and working V1 remain unchanged. Host integration and production release gates are still open.

## V33 managed enrollment
Optional consent-based central enrollment and persistent identity revocation: see V33_MANAGED_ENROLLMENT.md. This is not a remote PC control feature.

## V34 — persistent audit and managed local administration (staging)
See [V34_AUDIT_AND_ADMIN.md](V34_AUDIT_AND_ADMIN.md). Optional audited managed security starts paused; no public or remote administration added. Existing V1 remains unchanged. Actual Windows/OAuth/SDK acceptance is still required.

## V35 — project isolation
See [V35_PROJECT_ISOLATION.md](V35_PROJECT_ISOLATION.md). 14 new and 82 inherited tests passed, plus real Linux non-privileged synthetic permission probe. No Windows containment claim or live deployment.

## V38–V39 update
See V38_V39_COMPLETION.md for the integrated local admin panel, package verification, synthetic benchmark and remaining host blockers. No live public activation is approved.

## V40–V41 consolidated staging candidate
Optional provider-asserted authentication assurance integrated with both token verifiers and strict audited managed admission. Read `V40_V41_AUTH_ASSURANCE.md`. Real IdP login/passkeys, SDK binding, Windows enforcement and public release remain unverified.

## V42 local HTTP candidate
See V42_LOCAL_HTTP.md. Adds a limited authenticated loopback JSON transport test path; no public deployment or full SDK support. V41 remains the baseline; existing live server is unchanged.

## V43 local sessions candidate
See V43_LOCAL_SESSIONS.md. Optional authenticated session lifecycle with bounded capacity and fixed expiry, native output parity and concurrent ID handling. V42 stateless profile remains the default. Local test profile only; no public or live SDK deployment.

## V44 optional local SSE final-result profile
See V44_LOCAL_SSE.md. V43 JSON mode remains the default. One complete native result event per successful ordinary POST; no live progress, reverse callbacks, GET stream or replay. Local synthetic fixture only, not public deployment.

## V45 optional live progress
See V45_LIVE_PROGRESS.md. Request-scoped upstream progress over opt-in local SSE; no reverse callbacks or official SDK binding. Prior defaults preserved.

### V49 guarded failover
See `V49_GUARDED_FAILOVER.md`. Optional guarded local session facade; no live deployment approval.

V50: See V50_AUTH_JSON.md for strict token parsing and test evidence.
