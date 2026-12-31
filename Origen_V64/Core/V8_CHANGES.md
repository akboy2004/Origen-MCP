# V8 — Universal MCP routing foundation (local staging)

## Implemented
- V7 adapter and helper Python files are unchanged. New modules `universal_router.py` and `sdk_transports.py` are opt-in, independent of the running gateway. No existing tool names or permissions were changed.
- `UniversalRouter` routes by (server_id, original_tool_name), discovers paginated tools and keeps their original schemas and metadata. Default deny, explicit per-route tool grants or locally chosen allow-all, plus mandatory request-scoped authorization callback. Discovery and calls are checked separately, including before execution and before releasing results.
- Independent route concurrency, bounded queue admission, configurable per-route workload budgets, per-operation session cleanup and no application-level automatic tool retry after failure. No silent argument clamping or result truncation. Original typed results returned intact to the trusted host, including error flags, native image/content blocks and structured data. This is NOT a guarantee that ChatGPT sees all metadata or that the upstream server is safe. The host must apply its own data-disclosure policy to all result fields and progress messages before returning them to a model.
- Optional progress callback bridge rechecks authorization. Cancellation propagates locally and unwinds the context manager; whether remote execution stops is SDK/upstream-dependent. No end-to-end notification bridge has been wired.
- SDK connector factories for stdio, Streamable HTTP and legacy SSE. API target: stable Python MCP SDK 1.x >=1.30.0, not 2.x. Actual SDK is absent from build environment; factories have mocked dispatch tests, and HTTP policy uses real installed httpx locally. No automatic install or update. No paid service.
- Locally configured remote endpoint (HTTPS or explicit loopback HTTP without headers); TLS verification, no environment proxies, cross-origin requests and redirects rejected. Set canonical endpoint directly. Origin check is not a DNS pin, egress firewall, private-network sandbox or a substitute for trusting a server. Configure DNS/egress policy at host level; upstream tools may make their own requests.
- Absolute locally selected stdio executable, optional SHA256 digest, explicit arguments and environment. No request-controlled command launch. SDK may inherit a default environment subset. Executable digest alone does not validate packages, scripts, or subprocess trees. Run untrusted servers under a separate low-privilege OS account/sandbox; this code does not implement one.

## API integration example (illustrative only; use an authenticated host and actual reviewed endpoint)

```python
from universal_router import ServerRoute, UniversalRouter
from sdk_transports import HttpConnector

# The real host must implement authorize_request using verified server-side identity,
# audience/scope, expiry and revocation, not caller-provided strings or tool arguments.
# This example is not a standalone server and intentionally has no insecure auth fallback.
router = UniversalRouter([
    ServerRoute('local_engine', HttpConnector('http://127.0.0.1:9000/mcp'),
                tools=frozenset({'get_scene_info', 'look'}), timeout=240),
], authorize_request)

# In an already authenticated host handler:
# principal = verified_request_context()
# tools = await router.list_tools(principal, 'local_engine')
# result = await router.call_tool(principal, 'local_engine', 'look', {'mode': 'viewport'})
# Return approved native result through the real host's SDK integration.
```

For a trusted installed local MCP use `StdioConnector(command=absolute_reviewed_executable, args=(...))` as the connect factory. For an approved legacy remote server use `HttpConnector(canonical_url, transport='sse')`. Register routes locally at startup, never allow an AI caller to register arbitrary endpoints or programs. `allow_all_tools=True` is only for a deliberately trusted server whose tools (including destructive tools) are authorized by a separate real policy. Do not equate annotations/readOnlyHint with actual permission.

## Verification and limits
- 106 tests passed across four test invocations: 24 new tests and all 82 inherited tests. V8 test output files contain the current run evidence. Existing Python source files byte-compared against V7.
- No real SDK handshake, remote OAuth login, native ChatGPT publication, live model change, network penetration test or Windows deployment performed. No original OAuth core source present.
- Not a public MCP server. This version adds an importable routing foundation, not automatic MCP registration into ChatGPT. No new remote tools exposed. Gateway integration must preserve host auth, data filtering and real SDK contracts. Native outputs can carry secrets or malicious instructions; the router trusts the host to enforce disclosure policy and clients to treat content as data. The router does not independently enforce every upstream tool's argument semantics/schema or verify its identity beyond transport configuration.
- Per-operation sessions are used intentionally until safe persistent session ownership and lifecycle are implemented. Session-dependent tools and workflows may require persistent upstream sessions; reconnect/pooling remain pending. Budgets apply after SDK parsing/serialization and are not hard memory/network limits. Rate limiting across requests, per-user quotas and real OS isolation remain host work. Timeouts cooperative, not hard termination.
- MCP SDK 2.x / 2026 protocol negotiation, resources, prompts, sampling, elicitation, apps, tasks/MRTR, native dynamic registration, protocol event routing, actual downstream auth and full conformance remain pending. Do not downgrade a working host SDK to use these factories; first review actual environment and adapt in staging. Other reviewed connectors can be injected into the router without changing its core.

Security reference: https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-5h93-6whr-6q8j (cross-origin redirect exposure; fixed in 1.30.0 / 2.2.0 according to advisory). This is one advisory, not a complete CVE audit.

## Deployment gate
Keep V7 in service unchanged. Test V8 in a separate local staging folder; never copy over model_server.py, bridge_server.py, server.py, .env or live projects. No public release until actual OAuth source, dependency lockfile, complete identity checks, safe runtime isolation and real transport conformance tests pass. Existing V7 installation instructions are for its original Blender adapter only; V8 router does not start automatically. No additional software or service charges incurred; existing electricity, hardware, internet/domain costs excluded.
