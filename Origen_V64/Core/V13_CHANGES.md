# V13 — Integrated local gateway foundation

Base: exact V12 ZIP. All inherited Python files unchanged. Added `integrated_gateway.py`, `local_gateway.py`, and `test_integrated_gateway.py`.

## What is integrated
- Reviewed config and approval receipt -> SDK connectors (v1 family) -> capability grants -> V10 verified identity policy -> V11 persistent router -> native return object.
- Trusted host dispatch for tools, resources, templates, prompts, capability query and server discovery. The host supplies the verified async callback; remote parameters cannot select identity, endpoint, executable or permissions.
- Reviewed config and receipt are checked at authorization checkpoints. Detected changes latch denial until restart/review. Local config and state need owner-only ACLs; checks do not stop an already-executed side effect, do not detect changes that are made and reverted between checks, and are not a defense against a compromised local operator. Repeated file reads and verifier calls have overhead; benchmark on the actual host.
- Opt-in local STDIO SDK v1 bridge for one approved upstream per launching client configuration. Original tool names and descriptors, direct CallToolResult return, optional progress relay. Other approved routes remain available to trusted in-process host dispatch. Separate local STDIO entries can target separate upstreams without name collisions. No listener, no OAuth bypass: local bridge trusts the launching OS user/process and MUST NOT be exposed over a public tunnel or unauthenticated network bridge. No network binding is performed.
- No automatic retries, dependency install or paid service. Existing Blender adapter and OAuth server untouched.

## Local staging usage
Review existing `mcp_config.example.json` and `mcp_policy.example.json`; use real approved absolute executable paths or reviewed HTTPS URLs. Run manager preview and approval locally; use the printed actual config digest. Use the existing reviewed MCP SDK v1.30+ environment; do not downgrade or install unreviewed packages. Example after local approval:

```
python local_gateway.py --config mcp_config.json --state local-state --server local-example --trust-local-client
```

This is a STDIO protocol process, not an interactive terminal UI. Configure a local MCP client to launch it; use absolute paths and protect the state with OS ACLs. Only the selected route's credentials are resolved. For actual remote integration the original host must construct `IntegratedGateway.from_reviewed_config(...)` using a `GatewaySecurity` instance with reviewed per-identity grants and call `dispatch(verified_async_callback, method, params)` on the same event loop. Close the runtime on host shutdown. Do not use the local-process identity for remote requests. The dispatch API is not a complete wire protocol server.

## Verification and remaining blockers
14 new mock/in-process integration tests passed; all 196 inherited tests passed in three groups (172 + 9 + 15). Actual SDK packages are missing from this environment; local SDK bridge registration, wire results, progress signatures, real transport negotiation, remote OAuth and Windows are unverified. Resources and prompts are available at trusted dispatch layer only; local STDIO bridge advertises tools only. Sampling, elicitation, Apps, tasks, MRTR and SDK v2 integration are not implemented in V13. SDK v1 and v2 interfaces differ; no dependency was installed/downgraded. No public deployment approval. Original gateway sources, dependency lock, provider verification and actual client conformance remain required. See RELEASE_GATE.md for previous blockers.
