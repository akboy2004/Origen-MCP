# V11 — persistent routing and stability (staging)

V10 archive is the base. All 29 inherited Python files are byte-for-byte unchanged. Two files are added: `persistent_router.py` and `test_persistent_router.py`. No new third-party dependencies, no paid services and no live deployment.

## What works in offline tests

- Optional persistent connections, exclusive leases, bounded global and per-upstream connection counts, idle expiry and controlled shutdown. Independent servers can execute concurrently. Existing routes remain one-connection-per-operation unless locally opted in.
- Explicit trusted partition callback; supplied V10 `gateway_partition` derives a partition from verified identity, credential identifier, current effective scopes, local revocation generation and server ID. Never use arbitrary client-supplied session IDs. Recheck authorization and partition before dispatch and before output delivery.
- Connector lifecycle in a dedicated task (same task enters and exits), with empty ContextVar context to prevent capture of the first request's context. Use only locally reviewed connectors with fixed upstream credentials and no request-specific callbacks. No automatic forwarding of client bearer tokens. Credential/config rotation requires closing and rebuilding the pool.
- No automatic replay of uncertain operations. Failed/cancelled leases retire; later requests can open a new connection. Connection establishment failures use bounded configurable cooldown. No background retries or write recovery promises.
- Discovery caching is OFF by default. Optional bounded TTL per pooled session, explicit listing refresh, refresh on missing tool, local invalidation hook for list-changed events, and defensive copies. Existing authorization and route restrictions still apply. A removed tool can remain in a cached list until invalidation/expiry, so keep caching disabled for volatile or untrusted routes. Notification wiring is not implemented here.
- Native results remain the exact objects returned by upstream (including error flag, images and structured data); existing payload budgets apply. Local aggregate health counters do not expose credentials, partition IDs, tool names, arguments or outputs.

## Example integration (trusted host, not a remote MCP tool)

```python
from persistent_router import PersistentRouter, PoolPolicy, gateway_partition

# `routes`, `security` and `capability_grants` are the locally reviewed V10 configuration.
router = PersistentRouter(
    routes, security.authorize, grants=capability_grants,
    pool_policies={"blender": PoolPolicy(idle_seconds=30, discovery_ttl=0)},
    partition=gateway_partition(security), max_connections=4,
)
# Keep router alive in the actual host lifecycle, not per HTTP request.
async with security.request(verify_current_request) as handle:
    result = await router.call_tool(handle, "blender", approved_tool_name, arguments)
# On host shutdown: stop ingress, drain ongoing operations, then await router.aclose().
```

The example assumes a verified access-token adapter and an authorized route already exist. `gateway_partition` relies on V10 internal registry and should be reviewed on upgrades. A custom partition callback must isolate authenticated identity, credential, effective permission and local upstream configuration; a constant partition for multiple users is unsafe. This is not an operating-system sandbox. Local revocation prevents reuse under a new generation but does not immediately kill idle processes; idle expiry or controlled shutdown closes them. Shutdown may interrupt active work if the host fails to drain it. Connector cleanup and cancellation are cooperative; no guarantee about uncooperative subprocesses.

## Test evidence

- Combined run: 174 tests passed (154 inherited + the initial 20 V11 tests).
- Final V11 targeted run: 23 tests passed after additional scope/revocation, permission-compatibility and single-session capacity changes. 177 distinct tests across these runs. Existing code was unchanged by final targeted fixes.
- Mock counts: 3 consecutive requests reused one connection with two reuses; optional caching avoided an additional two-page discovery. These are operation counts, not real network latency benchmarks.
- No actual MCP SDK, FastMCP, Windows, Blender/Unity, public endpoint or OAuth provider testing of V11. Real SDK cross-task call lifecycle must be tested before activation. The original `server.py`, `bridge_server.py`, `model_server.py` and pinned dependency lock remain unavailable. Actual transport reconnection, server notifications, sampling, elicitation, MCP Apps, MRTR, durable tasks, Windows process containment and live conformance remain release blockers.

No production approval. Additional software/service cost: zero; electricity, internet, hardware and any optional domain are separate.
