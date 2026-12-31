# V28 — Scoped task and resource subscription bridge

## Delivered
- `protocol_extensions.py` implements an optional trusted-host integration for the MCP 2026-07-28 Tasks extension (`io.modelcontextprotocol/tasks`) and resource subscriptions. No existing Python files or dependencies are changed.
- Task calls require an explicitly negotiated protocol and extension, a reviewed local route, a verified caller, and permission to call the actual discovered tool. The host supplies a trusted raw dispatcher with real protocol framing, negotiated capabilities, and routing headers. It must not be a remote-supplied callback.
- `tool_task()` preserves immediate results or the original task creation result. A same-task, same-connection scope binds subsequent `get()`, `update()` and `cancel()` to the task ID returned by that tool. It checks configuration and authorization before/after dispatch. No arbitrary task-ID lookup, automatic call replay, task enumeration, or silent result modification. Input response keys must have been returned as outstanding by the server and cannot be resent automatically. The host must obtain appropriate consent for input responses and honor upstream polling intervals. Cancellation acknowledgement does not establish cancellation success.
- `watch_resource()` opens a dedicated `listen(resource_subscriptions=[uri])` stream using the reviewed SDK 2 connector by default. It requires exact URI grants and upstream acknowledgement of the URI. Only matching authorized events are delivered; authorization is rechecked at each event and after delivery. The host supplies a trusted event classifier (use `sdk2_resource_uri` for typed SDK events). Closing the owning scope or cancellation closes the stream. A disconnect requires a fresh subscription and resource read, not automatic replay. Idle revocation is bounded by the configured scope timeout; the host should cancel its watcher promptly on logout/revocation.
- No automatic change to V1/V27, no new listener or credential export, no software installation or paid services.

## Integration and limitations
This is an additive host API, not a new HTTP server. The original gateway must call these methods from authenticated host code; never expose a verifier, dispatcher, or session handle as remote arguments. Host must enforce negotiated client/server capabilities, correct `Mcp-Method`/`Mcp-Name` headers, SDK protocol framing, safe exception mapping, and any per-client quotas. The Tasks scope is intentionally limited to the active verified request; durable cross-session task resumption and subscriptions to task notifications are NOT implemented by this module. V21's local durable task store remains unchanged and is not automatically mapped onto the remote Tasks extension. Older 2025 task and subscription semantics are different and are not forced through this adapter. SDK 2.x is absent in the development environment; actual SDK wire conformance, typed subscription acknowledgement, HTTP framing and remote host integration require target-host verification. No new public release approval.

## Tests
14 new tests passed in `V28_TESTS.txt`; 142 targeted inherited tests passed in `V28_REGRESSION.txt`. New tests use an actual reviewed config/receipt and GatewaySecurity with controlled upstream fixtures, not real ChatGPT or SDK. Full 371-test historical V27 suite was not rerun in this iteration. Existing V27 source bytes and V1 rollback archive verified during packaging.

References (protocol and SDK documentation):
- https://tasks.extensions.modelcontextprotocol.io/specification/2026-07-28/tasks
- https://py.sdk.modelcontextprotocol.io/client/subscriptions/
- https://blog.modelcontextprotocol.io/posts/2026-07-28/
