# V42 — Assured local HTTP integration candidate

The V41 package is the exact base. No existing Windows installation, OAuth account, public listener, DNS, tunnel or provider configuration has been modified. This is a local test integration, not a replacement for the full SDK.

## Implemented

`loopback_mcp_http.LoopbackMCP` is a constrained ASGI HTTP adapter for a single locally reviewed route on a single `UnifiedHost` and `AssuredManagedSecurity` instance. It accepts only IPv4 loopback peer `127.0.0.1`, literal reviewed loopback Host and `/mcp` POST. It rejects forwarding headers, foreign Origin, session identifiers and unsupported methods. The local host must bind loopback and disable proxies and forwarded-header trust. An intermediary can appear as a local peer: these application checks alone are NOT a public access security boundary. Do not connect this adapter to Cloudflare, Tailscale Funnel, reverse proxies or a public listener.

The adapter implements a limited legacy 2025-11-25 stateless JSON-response profile: initialize, initialized notification, ping, tools/list/call, resources/list/read/templates and prompts/list/get. A route and enabled capability groups are explicitly selected locally. Discovery pagination is collected and filtered by the existing gateway. Native tool results retain JSON values, ordered content, image/audio base64 strings and metadata where present; Pydantic serialization uses protocol aliases, omitting optional None fields. No summary, image resampling or partial/truncated response is generated. Responses beyond configured budgets fail explicitly. Only reviewed upstreams may be used because native result contents and metadata may themselves contain sensitive information.

Every ordinary call passes through V41's assured managed host authorization, enrollment registry, audit and grant checks. Missing/invalid token or a revoked identity fails closed; prior authenticated identity, credential ID and scopes must remain unchanged during an HTTP operation. A final authorization and epoch/generation check occurs before response delivery. Admission uses existing configurable rate buckets (ordinary operations currently consume a transport preflight and a gateway admission; initialize/ping use one). The adapter has a 16-request inflight bound and body/response budgets. No automatic retry of failed tool mutations. No new remote tools or remote admin methods. No secret/token values in normal adapter diagnostics. Test signing keys are generated temporarily; no live credentials packaged.

`assured_gateway.py` has one backward-compatible change: optional expected verified-access continuity on the local binding. This is not a trust boundary against malicious in-process Python. Existing calls with no expected value behave as before.

## Deliberate limitations / deployment blockers

No real MCP SDK installed in the build environment; package-index download returned no matching distribution. This is not SDK v1 or v2 conformance, nor complete Streamable HTTP. No SDK listener, SSE, modern 2026 protocol, sessions, progress notifications, cancellation notifications, reverse callbacks, remote task extensions, OAuth discovery/login/PKCE flow, real IdP integration or public access. The adapter returns an explicit error on unsupported operations; it does not silently negotiate unsupported features. Bearer credentials on local plaintext HTTP are only suitable for controlled fixture testing; do not use with real provider tokens without a reviewed transport and security design. Existing remote gateways are unchanged. Do not use this transport for public deployment, including through a tunnel. Existing V41 trusted-host extension interfaces remain available independently. Windows containment, actual provider integration, actual remote SDK/client tests and public release gates remain open.

## Test reproduction (separate extracted package; no live gateway)

```
python -m unittest -v test_loopback_mcp_http.WireTests test_loopback_mcp_http.ResourceWireTests
python -m unittest -v test_auth_assurance test_assured_gateway test_integrated_gateway test_gateway_security test_defense_gateway test_managed_enrollment test_persistent_audit test_universal_router test_capability_router test_v30 test_secure_interactions
```

The local TCP test uses installed uvicorn/httpx with an ephemeral loopback port and fixture signed RSA tokens, then shuts down the fixture. Remaining tests use in-process ASGI/controlled upstream fixtures, not live Blender, ChatGPT, Unity or an IdP. 31 test executions (22 new, 9 inherited) and 183 targeted regression executions passed; the 9 inherited cases also occur in the regression run. 214 executions total, not 214 distinct new tests. No dependency installation or paid service activation. Actual Windows host and real SDK are not verified.

Transport reference: https://modelcontextprotocol.io/specification/2025-11-25/basic/transports . The adapter is a deliberately smaller local test profile, not an implementation claim for the complete specification.
