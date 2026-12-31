# V49 — guarded local failover sessions

Staging candidate built from the exact V48 ZIP. No live host, provider, editor, public endpoint, or production SDK installation was modified.

`FreshSessionFailover.new_session(login, guarded=True)` yields a restricted trusted-local facade for ordinary tool, resource and prompt operations. Before each admitted operation, on every forwarded progress callback, and before returning the native result, it checks the selected reviewed endpoint, its current authorization gate, and the same verified identity, credential and scopes. Monitoring and verification checks serialize across SDK callback tasks. The facade is owned by the task entering the context, rejects use from other tasks, and closes on error, cancellation, or context exit. Late progress is rejected. Native result objects are returned unchanged. No operation replay, mid-operation provider migration, raw SDK method delegation or remote registration. Any already admitted upstream mutation may have happened even when its result is denied; do not blindly retry. These checks are not a substitute for live server-side revocation and per-tool authorization. Local code is trusted, not a Python sandbox. Gate changes between checkpoints cannot retroactively retract data already delivered. The existing raw mode remains for compatibility and does not have these added checks; explicitly select guarded mode for the new behavior. Subscriptions, reverse callbacks and other SDK-specific operations are not enabled through this facade; use separately reviewed routes for them.

Example for an existing reviewed local coordinator (no real URLs, secrets or public activation):

```python
async with coordinator.new_session(reviewed_login, guarded=True) as session:
    listing = await session.list_tools()
    result = await session.call_tool("reviewed_tool", {"example": True})
```

## Evidence
- `V49_GUARD_TESTS.txt`: 21 executions passed (9 new cases, 12 inherited cases). Signed RSA test credentials and a simulated SDK connector, not an actual external IdP or SDK.
- `V49_REGRESSION.txt`: 86 selected executions passed, overlapping with inherited tests.
- `V49_TIMEOUT_RECHECK.json`: the three V48 timeout modules rerun with 35-second budget, 41 executions passed, zero skips. This resolves the observed short-budget timeout for these three modules, not the entire regression suite.
- `V49_RUNNER_TESTS.txt`: 12 executions passed after adding the new module to the explicit runner allowlist (overlap with the selected regression).
- Actual MCP and FastMCP are absent in this environment. No full V49 suite, actual provider switch or Windows OS test is claimed. Prior V46 real SDK 1.29.0 checks remain historical, not production certification.

## Gates still open
Actual Windows editor/worker containment, actual provider MFA/passkey login and revocation, actual sandboxed MCP Apps rendering, remote bidirectional callback parity, real cross-provider connectivity and target supported SDK integration require the real host/source/provider. Do not expose local staging transport publicly. Obtain the sanitized original gateway source and dependency files (never passwords, .env, tokens, private keys, credential stores or secrets), reconnect the actual OAuth connector, and test side-by-side. No additional paid service or dependency was added. Preserve V1 rollback. Public release remains blocked.
