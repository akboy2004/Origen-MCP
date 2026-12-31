# V60 private desktop candidate

See the outer V60_AUDIT.md for current evidence. Public activation remains blocked. Earlier entries below describe inherited tests.

# Origen MCP 0.34.0 and Hardened V52

Local staging only. Public deployment remains blocked. Read [V52_GUIDE.md](V52_GUIDE.md) and [V52_RESULTS.json](V52_RESULTS.json) first. Earlier reports below are historical.

# V47 — NOT APPROVED FOR PUBLIC DEPLOYMENT

See [V47_REMAINING_INTEGRATION.md](V47_REMAINING_INTEGRATION.md). 18 new local tests and 113 selected regression executions passed; full discovery timed out. Real provider, Apps rendering, Windows isolation and public failover remain open. No production settings changed.

# V46 release status: NOT APPROVED FOR PUBLIC DEPLOYMENT

Strict operation continuity, task recovery identity checks, and real local SDK 1.29.0 STDIO/HTTP acceptance now have test evidence. No production SDK gate was weakened. See [V46_CONSOLIDATED_INTEGRATION.md](V46_CONSOLIDATED_INTEGRATION.md) for exact scope and remaining live gates; previous reports below are historical. Live OAuth connector failed, and original live source, target Windows containment, actual IdP and reviewed production SDK remain unverified.

# V37 evidence (not production approval)

26 new and 121 targeted inherited tests passed. Owned connector recovery, negative probe monitoring and local alert policy tested with fixtures; real Cloudflare, Windows and remote SDK remain unverified. See V37_CONNECTIVITY_AND_ALERTS.md. All prior public gates remain.

# V32 — Staged defense gateway

See [V32_DEFENSE.md](V32_DEFENSE.md). Configurable admission budgets, local pause, bounded privacy-conscious security event reporting. 12 new tests and 119 targeted inherited test executions passed. No public activation or production approval.

# V31 — Safe local integration

See [V31_APPROVAL_AND_SAFE_INTEGRATION.md](V31_APPROVAL_AND_SAFE_INTEGRATION.md). Read-only local overview and offline native payload check added; no security-sensitive changes activated. 12 new and 84 targeted inherited tests passed. Public release not approved.

## V30 evidence (not production approval)

See [V30_INTEGRATION.md](V30_INTEGRATION.md). 12 new and 136 distinct inherited targeted tests passed. Full discovery timed out; real Windows, SDK, OAuth and public release gates remain open. Do not replace the working V1.

# V19 operations evidence

39 fresh targeted tests passed. Windows logon registration and real GPU not tested; actual OAuth, SDK and public release gates remain open. See V19_OPERATIONS.md.

# v4 release gate — 2026-12-17

Base: Hardened v3 archive. This is an additive Blender inspection adapter patch, NOT a replacement for the original OAuth server. No changes on the Windows host or to the currently running connector were made. No dependencies purchased or installed.

## Evidence from the existing live connector (not v4)
- `origen_auth_check`: gateway reported `authenticated=true`, `authorized=true`, `synthetic=true`, `unity_access=false`. Synthetic proof only; not independent token verification.
- All four upstream inspection schemas were retrieved (`get_scene_info`, `look`, `search_assets`, `get_addon_status`).
- `origen_blender_status`: native structuredContent and content arrived. Blender 5.3.0, addon 2.7, protocol 21 expected/actual, server 2.6.5, source native, telemetry consent false, premium generators empty. Upstream reports 2.6.7 available; no update was executed. These are reported values, not independently validated versions.

## Changes
- Native ordered success content blocks preserved, including multiple images and resource blocks. No gateway summarization, image re-encoding, silent truncation or link dereferencing. Structured JSON retained. Exact JSON text fallback added when equivalent native text isn't present. Combined size capped; oversize rejected explicitly.
- Result-level `_meta` intentionally not promoted or forwarded by this adapter (may contain client-only or sensitive data). Block metadata remains part of native content. Error content is replaced by a fixed safe diagnostic with native error status for upstream-reported errors. Other runtime exceptions use the existing safe generic exception. No blanket secret detector is promised: authorized upstream data must itself be scoped to permitted scene information.
- Owner check repeated before returning schema or data; this invokes the existing owner guard, not independent token revocation or signature checks. No automatic write retries or changes to existing modeling tools.
- Text fallback may duplicate semantically equivalent JSON formatted differently, and reduces maximum accepted result size. Client rendering and model context limits can still affect what ChatGPT actually sees. No full wire fidelity claim until real SDK/host test.

## Critical remaining blockers (do not publish solely on basis of these tests)
1. Obtain `server.py`, `bridge_server.py`, `model_server.py` and actual dependency lock from the Windows host (exclude .env, OAuth secrets, tokens, credentials, logs containing secrets). Review verification method, issuer, audience, expiry, scope, owner ID, redirect URI exact matching, PKCE, state binding, token revocation, replay/session isolation and per-tool authorization. OAuth tokens may be opaque; do not assume JWT.
2. Run dependency inventory and an up-to-date vulnerability audit in the actual pinned environment. For example, if already installed, `python -m pip_audit --strict`; do not confuse auditing an unrelated Python environment with auditing the server. Review trusted package sources and hashes before upgrades. No dependency audit completed here.
3. Run `python personal_host.py doctor` and `python -m unittest discover -v` in the correct environment. Ensure original gateway dependencies and approved upstream are already cached. Confirm Windows ACLs and least-privilege process isolation. Do not install/start public tunnels automatically.
4. Start local staging gateway only after backing up files and preserving unsaved Blender scene. Run `python security_probe.py` against the approved loopback endpoint; negative checks cover anonymous and invalid tokens. Separately test expired/revoked tokens, wrong audience/issuer, wrong account and cross-user state with controlled test identities and no credentials in outputs.
5. With real SDK and authenticated host, run text/JSON/multi-image parity tests and compare native result content, order, image hashes and structured data at the receiving client. Test result error flags, larger outputs, timeouts, cancellation, unsupported content types, resource links and capability negotiation. Existing mock tests cannot establish these properties on wire. Confirm host-specific handling of metadata and context limits.
6. Review remote code execution risk of existing `origen_blender_model` (arbitrary Python input); keep public access blocked until explicit per-tool authorization, containment, and user approval gates are tested. Do not expose arbitrary code to unauthenticated or unauthorized callers. Existing tool left untouched.
7. Verify secure public endpoint, Cloudflare limits, origin protection, auth redirects, transport and protocol compatibility. Progress, resources/list/read, prompts, sampling, elicitation, MCP Apps, task polling and multi-server routing need separate capability-aware implementation/testing in base gateway. No claim they are supported by current adapter.

The user may keep existing gateway running unchanged. v4 is a staging patch, not production security certification.

## V10 additive status
Verified-facts authorization policy, local revocation generation, per-request context lifecycle and legacy identity bindings have been implemented and tested with synthetic verifiers. They are not wired into the existing OAuth server. Signature/introspection verification, real provider revocation, actual PKCE, bearer replay protection, HTTP middleware coverage, Windows sandbox and public deployment remain unverified. See V10_CHANGES.md and WINDOWS_ISOLATION.md. No public release approval.

## V11 additive status

Persistent connection pool, idle cleanup, bounded reconnect cooldown and optional discovery caching passed mock tests. No real SDK or host integration yet. Verify connector lifecycle and cross-task use, authentication partition binding, notification invalidation, native output parity, reconnect after network/process failure, actual latency and resource use before activation. No production approval. See V11_CHANGES.md.

## V12
Local management foundation only. The actual gateway must integrate reviewed routes and enforce real authentication and session permissions. Config approvals are local receipts, not signed release evidence. No public release approval; previous blockers remain. See V12_CHANGES.md.

## V13
Integrated trusted host dispatch and local-only single-upstream SDK v1 tools bridge added. 210 distinct offline tests passed in groups; actual SDK absent, wire bridge unverified. Remote verifier integration and all previous public release blockers remain. Never use local-process trust as network authentication. No public release approval.

## V15 acceptance status
227 distinct tests passed in fresh separate runs (219 inherited, 8 new). Local subprocess and HTTP wire fixtures passed, but real SDK, actual OAuth, Windows isolation, live client capability and public deployment tests remain blocked. See V15_ACCEPTANCE.md and V15_LOCAL_HOST_REPORT.json. No production approval.

## V20 evidence (not a release approval)
20 new tests and 57 targeted inherited tests passed. Desktop GUI smoke verified on Linux Xvfb; authenticated vault encryption/tamper rejection tested with real cryptography. Vault gateway construction tested with mocks. Actual Windows ACL behavior, desktop, GPU, real OAuth/SDK, public security, native client compatibility and unattended vault unlock remain pending. Do not expose the management layer remotely. See V20_OPERATIONS.md.

## V21 evidence
19 new and 82 targeted inherited tests passed. Real local fixture-process interruption recovered without replay. Durable task records and JSON result retrieval implemented in an opt-in trusted host API; remote protocol advertisement, real OAuth, Windows ACLs, SDK/client integration, live performance and previous public release blockers remain. See V21_DURABLE_TASKS.md.

## V22 evidence
17 new connectivity tests and 67 targeted inherited tests passed. Named tunnel config generation and non-executing plan previews only; no provider login, DNS, tunnel activation or public approval. Real OAuth, actual provider clients, public URL and Windows ACL tests remain blockers. See V22_CONNECTIVITY.md.

## V23 evidence
17 new and 81 targeted inherited tests passed. Local staging and isolation configuration helpers only: no real Windows Sandbox/Podman execution verified, no live-editor isolation, no remote code execution approval. Verify actual OS enforcement, host ACLs, resource constraints and SDK/OAuth on the target host. See V23_ISOLATION.md. All previous production blockers remain.

## V27 consolidated candidate
371 fresh tests passed in separate groups (32 new, 339 inherited). Actual provider/SDK/Windows/client integration, remote Tasks and subscriptions, live sandbox and public deployment remain open. No production approval. See V27_COMPLETION_REPORT.md.

## V28 evidence
14 new and 142 targeted regression tests passed. Scoped task forwarding and exact-resource subscription forwarding work in controlled fixtures; actual SDK, HTTP framing, remote task persistence, original OAuth integration, Windows isolation and public deployment remain unverified. No production approval. See V28_PROTOCOL_EXTENSIONS.md.

### V29 update
Cross-request task polling registry and strict opaque-token introspection adapter are implemented and fixture-tested. This does not establish remote task persistence, provider compatibility, PKCE, or complete HTTP authentication integration. All previous live gates remain open. See V29_RECOVERY_AND_AUTH.md.

## V33 gate
9 new and 37 inherited authorization tests passed. No actual provider identity provisioning, managed transport, Windows isolation, or public deployment verified. All previous live gates remain. See V33_MANAGED_ENROLLMENT.md.

## V34 additional gates
- Verify protected audit key/registry ACLs, independent checkpoint retention, storage capacity, single writer, actual workload latency and recovery procedure. Fail closed on audit failure; no automatic resume. Verify all public paths use the same security instance and no alternative path bypasses it.
- Local administration is trusted in-process only; graphical controls and real identity-provider integration still pending. No hidden device control. Production gate remains blocked.

## V35 additional gate
Project broker is POSIX-only, local and read-only. Synthetic Linux worker fixture passed; Windows ACL/identity, actual editor sandbox, SDK/OAuth and public deployment remain unverified. No new remote file or Python execution tool. See V35_PROJECT_ISOLATION.md.

## V36 additional gate
Bind the secure interactive path to genuine host consent and negotiated callbacks, test real SDK and identity-bound transport, enforce App sandbox/CSP and tool-call permissions in the client, and prevent bypass via legacy trusted-host APIs. The new profile is not universal prompt-injection prevention. All previous public release gates remain open.

V39: local admin controller and GUI fixture tests, package validation and synthetic benchmark completed. Real host/provider/SDK/OS/public gates remain open.

V41: signed-access-token assurance, fixture introspection assurance and strict managed host credential binding tested. Real provider MFA/passkey assertions and enrollment, actual HTTP/SDK integration and all original Windows/public release gates remain open. Do not deploy based solely on the local tests.

V42: local HTTP JSON transport candidate tested with an actual loopback TCP fixture and signed synthetic provider claims. Not a public transport, not complete SDK or protocol support. All V41 real host/provider/SDK/client/OS and public release gates remain open. Do not tunnel or expose the adapter. See V42_LOCAL_HTTP.md.

V43: session lifecycle and concurrent ID controls verified on local fixtures including TCP. No SSE/reverse callbacks/real SDK or actual OAuth provider. Session invalidation is not cancellation or rollback of already admitted actions. All V42 and earlier public release gates remain open. Do not expose this test adapter through any public tunnel.

V44: optional local final-result SSE tested, including localhost TCP and revocation after response headers. No actual SDK, reverse callbacks, GET event stream, real OAuth provider, or public transport approval. All prior public gates remain open.

V45: opt-in local POST SSE progress validated with synthetic upstream and localhost TCP. No public exposure, reverse callback binding, actual SDK, real provider or Windows isolation verification. All earlier gates remain open.

V48: bounded module-level regression and Windows archive path validation. Selected tests passed; broader run incomplete. No live/provider/SDK/OS/public release gate closed. See V48_ACCEPTANCE.md.

V49: guarded failover checks locally tested; real provider/SDK/Windows/App acceptance remains open. See `V49_GUARDED_FAILOVER.md`.
