# Defensive security review — v3

## Scope and methodology

Input: existing Hardened v2 ZIP, original library `professional_server.py` (6007 bytes), and its included Python sources/tests. Review performed on Python 3.13.5/Linux. No live target scanning, account access, real tokens, destructive actions or external service modifications. Findings concern this adapter, not the absent base OAuth gateway. Priorities below are qualitative risk estimates, not CVSS scores or proven remote exploits.

| Pass | Method | Result |
|---|---|---|
| 1 | Read all v2 Python sources, original adapter, tests and launch docs; run baseline | 16/16 tests passed; identified validation, executable, probe and resource-bound gaps. |
| 2 | Review and patch input validation, subprocess trust, admission, discovery and output handling | Existing 16 tests passed again. |
| 3 | Add adversarial fixtures, 250 deterministic JSON boundary cases, real subprocess timeout/cancellation, executable digest, strict local probe | 31/31 tests passed. |
| 4 | Mock SDK integration, authorization ordering, read-only tool contract, sanitized failure and regression review | 38/38 tests passed. |

## Findings and changes

| ID | Priority | v2 weakness | v3 mitigation / caveat |
|---|---|---|---|
| A01 | High | JSON Schema evaluation ran synchronously in the async server; complex regex or references could stall it. | Separate bounded-input validator process, deadline/kill, Linux CPU/address-space limits; Windows OS-level memory limits remain open. |
| A02 | High | Schema-only endpoint bypassed validation and size bounds; complex/deep JSON serialized before shape validation. | Both schema and call paths validate; cap bytes, nodes, depth, integer size, finite numbers. |
| A03 | High | Dynamic dialect/rebasing and reference handling were insufficiently constrained. | Recognized dialects only, no nested dialects, identifiers/anchors/dynamic refs rejected, only recognized local pointer targets, empty retrieval registry. Some valid schemas fail closed. |
| A04 | High (local integrity) | PATH fallback could select an unintended uvx binary; persistent uv configuration could affect resolution. | Absolute reviewed executable only, optional expected hash, `--offline --no-config`. A local attacker with write access can still modify dependencies or race the executable check. |
| A05 | Medium | Owner checked only before queueing. | Recheck after lock acquisition, before spawning. Actual owner identity and token validation remain in absent `model_server.py`. |
| A06 | Medium | No rolling admission-rate ceiling for adapter. | 60 admissions/minute and 4 simultaneous admitted operations; not a gateway-wide HTTP rate limit. |
| A07 | Medium | Upstream stderr might expose sensitive path/token data via process logs. | Explicit stderr sink, generic upstream error message, fixed operation audit metadata. SDK/base logs and authorized result content may still contain sensitive data. |
| A08 | Medium | Pagination cursor type/size unchecked, empty cursor accepted as completion. | Validate cursor and tool names, reject duplicates, cap pages/count. Very large wire messages may already be parsed by SDK. |
| A09 | Medium | `check_anonymous` accepted arbitrary URL in Python function; security probe challenge detection matched substring. | Both probes accept literal loopback MCP URL only, no proxies or redirects; strict leading Bearer check. Strict challenge parsing may reject valid alternative multi-challenge formatting. |
| A10 | Medium | Existing tests checked names but not actual wrapper order or forwarding contract. | Explicit mock integration tests for denied owner/tool, recheck, schema-only, valid/invalid data, images/structured results, sanitized errors, Poly Haven restriction. |

## Public release blockers — not tested

- Obtain and inspect `model_server.py` and the actual dependency lockfile/SBOM. Check dependency advisories and provenance against exact installed versions; do not infer absence of CVEs from a package pin.
- Verify actual OAuth token signature/introspection, issuer, audience/resource binding, expiry, scopes, PKCE, redirect URI exact matching, token revocation and owner authorization. Do not pass client tokens through to upstreams. Test valid, wrong-owner, expired, wrong-audience and revoked tokens using test identities. Do not upload secrets.
- Verify authorization on every HTTP method/transport, session isolation, Host/Origin checks, request body size before JSON parse, network connection limits, per-client rate limits, cross-session access, authenticated cache policy and safe error/log handling. Probe success alone cannot establish these guarantees.
- Validate actual Windows process cleanup, subprocess stderr policy, dependency compatibility, upstream safe-mode behavior, file access controls, least-privilege OS account, cache integrity, local Blender service bind address, firewall, and real engine operations. Do not trust readOnlyHint as an authorization control.
- Enforce wire-level message size limits before SDK parsing and OS-level process/memory constraints for child workloads. Existing result cap is post-parse. Worker isolation improves responsiveness but is not a privilege sandbox.
- Verify real installed schemas for all four original tools, image feedback at normal sizes, actual OAuth success and denied write operations. Validate transport negotiation and actual clients before public use. No arbitrary shell/code execution, unreviewed file or network access, or unrestricted upstream forwarding.
- Stable named tunnel only after release gate passes: authenticated HTTPS, correct issuer/resource URLs, no public direct Blender endpoint, no secrets in logs, no caching of authenticated responses, failure/reconnect and recovery verification.

## MCP capability roadmap — not advertised as implemented

Keep the existing server capabilities intact. Review negotiated SDK/client support before adding resources/templates, prompts, progress notifications, cancellation forwarding, sampling, elicitation, MCP Apps or multiple upstreams. Each feature needs its own permission policy, bounded inputs/outputs, user approval for sensitive actions, and positive/negative integration tests. Use the existing gateway rather than replacing it with a permissive proxy. Do not grant unrestricted access merely to increase capability coverage.

References consulted for transport and configuration behavior:
- MCP Python SDK transport documentation: https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/client/transports.md
- MCP Python SDK stdio implementation: https://github.com/modelcontextprotocol/python-sdk/blob/main/src/mcp/client/stdio.py
- uv configuration: https://docs.astral.sh/uv/configuration/files/
- uv CLI: https://docs.astral.sh/uv/reference/cli/
- MCP specification release: https://blog.modelcontextprotocol.io/posts/2026-07-28/

These references are not proof that the uninspected installed SDK implements all current features. No paid service activated; no guarantee of zero security vulnerabilities or public production readiness.

## V10
Added a trusted-host authorization policy contract and optional legacy session binding. See V10_CHANGES.md for implementation and limitations. No claims of cryptographic verification, OS sandboxing or production security certification. Combined 154 offline tests pass.

## V12 local configuration boundary
Preview and approval do not execute or contact imported servers. Explicit local probe initializes the approved server and lists one page only. Secret references resolve only after exact config approval. Local OS ACLs and trusted operator review are essential; no protection against compromised local accounts or malicious approved executables is claimed. No automatic remote registration or listener. No new public exposure.

## V21 threat boundary
Encrypted job records and current route authorization protect stored results within the trusted host boundary. No persisted raw arguments or credentials. Uncertain operations never replayed. Same-user malware, storage rollback, Windows ACL enforcement and client-facing protocol wiring remain outside this implementation. See V21_DURABLE_TASKS.md.

## V23 scope
Separate local-owner Windows Sandbox job staging and rootless Podman preview; no host execution fallback. Digest checks and safe generated config do not certify runtime provenance or host OS isolation. Existing live Blender arbitrary-code tool remains high risk until separately contained and tested. No public approval. See V23_ISOLATION.md.
