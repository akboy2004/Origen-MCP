# V32 — Authorization defense, local emergency pause and security evidence

Approval: user approved staged security development. No network exposure, deployment, OS changes, paid dependency or modification to the existing V1 server was performed.

## Implemented
`DefenseGatewaySecurity` extends the existing `GatewaySecurity` and can be supplied to `IntegratedGateway` and `UnifiedHost`, sharing one instance with interactive and extension adapters. Existing grants, verified identity, credential binding, scope intersection, expiry and provider rechecks are retained. New global pre-verification request admission bucket, per-verified-identity bucket and concurrency limit, all configurable by trusted local code. Defaults: 240 global and 120 per identity burst, refill over 60 seconds, 16 active per identity. These are request counts, not image/data limits; review and tune to real traffic. No change to normal native result forwarding. A global flood may deny legitimate users; this is not network DDoS mitigation. Invalid identities cannot create unbounded buckets.

Local emergency pause is enabled by default on the new class. Explicit trusted host resume is required. Pause invalidates all active authorization generations and legacy session bindings; pause/resume during initial verifier or during authorization is tested. Per-identity revocation remains available. Pausing prevents new admissions and subsequent authorization checkpoints; it cannot undo effects already dispatched or guarantee termination of an executing editor command. The latch is process-local and in-memory (a new instance defaults to paused). No remote admin endpoint is provided.

Security events and counts are bounded in memory (event ring default 2048). Principal tags are keyed pseudonyms for the current process only; no raw tokens, subjects, client IDs, session IDs, tool names, paths, payloads or exception messages. Repeated denials within a configurable time window set a local report flag. Ordinary policy denials can also raise this flag; it is not proof of intrusion. Old events are overwritten and the loss count is reported. Not persistent audit, tamper-resistant storage, a SIEM, or an external alert delivery service.

## Trusted-host wiring example (not remote tool inputs)
```python
from defense_gateway import DefenseGatewaySecurity
from integrated_gateway import IntegratedGateway
from unified_host import UnifiedHost
# issuer, audience, grants, routes, caps, pools must come from reviewed local configuration.
security = DefenseGatewaySecurity(issuer, audience, grants)
ordinary = IntegratedGateway(security, routes, caps, pools)
host = UnifiedHost(ordinary)
# After local review, actual trusted provider verification and explicit approval:
security.resume()
# await host.dispatch(trusted_verify, method, params)
# Local administrator only:
security.pause()
report = security.local_report()
```
Keep same instance across all adapters. Do not expose the verifier, local controls or report as public MCP tools. This is not a replacement for real SDK middleware, OAuth provider authentication or OS isolation. For public deployment, all paths must pass the same authenticated boundary; no V1 bypass endpoint. Review configuration and tune rates locally before activation. Do not use start_paused=False in a production startup without equivalent verified local activation procedure.

## Evidence
12 new automated tests passed; 119 targeted inherited tests passed in this run (test_v29/test_v30 include shared inherited test cases, so no claim of 131 distinct cases). Actual native result object identity verified through UnifiedHost fixture. All previous Python sources unchanged. See V32_TESTS.txt, V32_REGRESSION.txt and SHA256SUMS.txt. No full suite rerun. No real SDK, Windows or network security testing. No paid dependency.

## Next gates
- Actual OAuth provider and SDK binding, MFA/passkeys at identity provider, PKCE/state/redirect and revocation, bearer replay risk and independent negative tests. Never log raw tokens. Do not implement incompatible bespoke OAuth replacement without source review.
- Actual editor containment with separate low-privilege account or OS sandbox; Windows ACL and approved project access. No unrestricted public Python or shell.
- Persistent audit protection, host-level emergency disconnect, offline backups and monitored security alerts; dependency/CVE audit of real pinned host environment.
- Remote MCP capability integration, Apps client sandbox, tunnel and failover only after identity and network gates; real stability, latency, native result parity and security tests.
- Original `server.py`, `bridge_server.py`, `model_server.py` and installed dependency inventory are still missing. Do not send secrets, tokens or .env. No production approval.

References: https://py.sdk.modelcontextprotocol.io/run/authorization/ ; https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html .
