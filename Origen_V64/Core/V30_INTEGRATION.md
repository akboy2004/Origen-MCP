# V30 — Unified host composition and recovered task mutations

## Delivered
- `recovered_mutations.py`: `MutableRecovery` extends the V29 encrypted recovery registry. A fresh authorized request may send `tasks/update` or `tasks/cancel` only after polling the original task and checking the same owner, reviewed route, upstream epoch and current permission. A write-ahead encrypted journal records each input request ID (HMAC) or cancellation before dispatch; a timeout, disconnect or invalid response leaves the attempted operation blocked from automatic retry. A received response does not prove that the task completed or was cancelled. Poll again. Inputs and credentials are not stored in the mutation journal.
- `unified_host.py`: common trusted-host facade for ordinary dispatch, reverse callbacks, MCP App resource reads, registered remote task initiation, recovery/polling/mutation and resource subscription forwarding. Shared GatewaySecurity instance required; each adapter retains its reviewed route and local permission checks. Ordinary native results are returned unchanged. Task initiation returns `(native_initial, local_recovery_handle_or_None)` to the host; it is not itself an MCP wire response. Task initiation via this facade requires a configured durable registry to avoid knowingly discarding a task scope. The host must supply negotiated protocol/extension support and a trusted dispatcher. No extra listener or public tool is exposed.

## Operating limits
- Register before any mutation. Use only this registry for subsequent task mutations; do not mix with direct live-scope or other gateway updates, share a registry key/directory across unrelated deployments, or delete/re-register a handle to bypass an uncertain attempt. Journal protection is per registry and per upstream task ID, not global exactly-once execution. A local operator can roll back or remove encrypted files; no rollback-resistant hardware store is claimed. Registry serializes mutation attempts in one event loop. Host must drain calls before closing; do not close/forget records during active operations. No automatic retry of ambiguous writes. A failure between upstream start and record commit can still leave an unregistered task. Capacity and TTL remain bounded by V29.
- This is a composition API, not a complete public OAuth/MCP server. The existing server source and real installed SDK are needed to bind callbacks, task framing, subscriptions and capabilities to actual authenticated remote connections. The host must ensure all adapters are constructed from the same intended reviewed configuration, negotiate support, and never expose verifier callbacks, keys, raw upstream sessions or dispatchers as tool arguments.
- Native App resources are forwarded, not executed or rendered. Actual client support is external. Existing V1 is untouched; do not replace it until live parity and security gates pass.

## Trusted local integration sketch
```python
from unified_host import UnifiedHost
from recovered_mutations import MutableRecovery
from protocol_extensions import VERSION, TASK_EXTENSION
# ordinary: IntegratedGateway; interactive: optional InteractiveGateway;
# ext: ExtensionGateway for the exact reviewed server; same GatewaySecurity.
# All objects are constructed by trusted local host code, not remote inputs.
registry = MutableRecovery(ext, private_dir, persistent_key,
    upstream_epoch=reviewed_epoch, durable_upstream_reviewed=True)
host = UnifiedHost(ordinary, interactive=interactive,
    extensions={ext.route.server_id: ext}, recovery={ext.route.server_id: registry})
# Only if the real client and upstream negotiated these capabilities:
negotiated = dict(protocol=VERSION, extensions={TASK_EXTENSION}, dispatch=trusted_dispatch)
initial, handle = await host.start_task(verify, ext.route.server_id, tool, args, **negotiated)
if handle is not None:
    current = await host.poll(fresh_verify, ext.route.server_id, handle, **negotiated)
    # When current state requests input and the authenticated user consents:
    # await host.mutate(fresh_verify, ext.route.server_id, handle,
    #                   action='update', responses=approved_responses, **negotiated)
# After draining active calls: await host.close()
```

## Verification and blockers
V30_TESTS.txt: 26 tests (12 new, 14 inherited). V30_REGRESSION.txt: 136 targeted inherited tests (including the same 14 V28 tests). 148 distinct tests across these successful runs. The separate full unittest discovery run timed out without a summary; it is NOT counted as a pass. All tests use local fixtures, not a real remote SDK. No host deployment, public endpoint or production approval. Outstanding: actual existing OAuth provider and PKCE/session isolation; SDK v1/v2 wire binding; Windows editor containment and ACLs; live tunnel activation; ChatGPT native Apps and task support; real latency and penetration testing. Original V1 remains authoritative. No paid service added.
