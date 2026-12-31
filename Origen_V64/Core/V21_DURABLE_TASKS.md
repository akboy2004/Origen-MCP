# V21 — Durable asynchronous tool operations

Additive, opt-in trusted-host API in `durable_tasks.py`. Existing direct MCP calls, routing, tools, security policy, dashboard, vault and startup supervisor are unchanged. No automatic installation, public endpoint, remote job advertisement or production deployment.

## Implemented
- Submit an approved `tools/call` operation as an independent asyncio task. A disconnected/cancelled requesting coroutine does not itself cancel the already submitted worker while the host event loop and usable verifier remain alive.
- Persistent task ID and state, latest numeric progress snapshot, list/status/result/cancel/remove APIs. Result storage retains the complete JSON envelope including ordered text, multiple native image blocks, structured data, error flag and result metadata. SDK model objects are exported to JSON using their aliases; this is JSON-value parity, not Python object identity or byte-identical wire encoding. The trusted host must preserve MCP metadata privacy when delivering the envelope to a client.
- Encrypt all job records with AES-256-GCM and a unique random nonce; task ID is authenticated as associated data. Separate HMAC-derived identity and encryption keys. No stored request arguments, raw tokens, passwords, notification message strings or raw exception diagnostics. Same-user compromise remains outside the protection boundary.
- Check current verified identity, route grants and local configuration on submit, polling, retrieval, cancellation and removal. Worker verification is bound to the original identity, credential, scope ceiling and revocation generation. A new authorized credential of the same identity may retrieve existing results if the current route grant permits it. Provider cryptographic verification/revocation must be implemented by the trusted host. No remote-supplied verifier closures.
- A process-exclusive advisory lock prevents two managers sharing the same job directory. Atomic encrypted writes, bounded active jobs, record and disk quotas. Progress snapshots are throttled, not a transcript of notifications. Existing synchronous MCP paths are unaffected.
- Following process death, previously active records become `interrupted_unknown`; jobs are NEVER automatically re-executed. Completed records remain retrievable. Cancel is cooperative; `cancelled_unknown` does not promise that the upstream tool stopped or that scene changes were undone. No exactly-once claim or durable execution continuation after process death. Under storage failure a surviving incomplete record remains uncertain.

## Trusted host integration example (not a standalone remote server)

```python
from durable_tasks import DurableTasks

# gateway: existing IntegratedGateway constructed from a reviewed configuration
# key: dedicated persistent random 32-byte key from a trusted local secret store
# verify: trusted async verifier that is valid outside the originating request
# private_job_dir: existing owner-only directory, dedicated to this gateway
jobs = DurableTasks(gateway, private_job_dir, key)
try:
    task_id = await jobs.submit(verify, "blender", "approved_tool", arguments)
    # Later authenticated calls, possibly using a new valid owner credential:
    state = await jobs.status(verify, task_id)
    if state["state"] == "completed":
        native_envelope = await jobs.result(verify, task_id)
    # await jobs.list(verify)  # authorized task IDs if initial acknowledgement was lost
    # await jobs.cancel(verify, task_id)  # explicit cancellation
    # await jobs.remove(verify, task_id)  # explicit cleanup after task stops
finally:
    await jobs.close()
```

Use real approved server/tool names. Do not close the manager at the end of each HTTP request: this example shows application lifecycle shutdown. `close()` cooperatively cancels outstanding jobs before releasing its lock; call it before closing the gateway. Create only one manager for each private directory. Use a dedicated key and directory per gateway/deployment; do not reuse with an unrelated configuration. Protect key and directory using OS permissions and reviewed local key management. On Windows, owner-only ACLs must be set and checked manually. Do not put the key in command-line arguments, public source, MCP inputs or reports. No plaintext fallback; existing reviewed free `cryptography` library required. Loss of key means loss of stored results. File deletion is not guaranteed secure erasure. Encrypted record rollback from a backup is not detected.

Default quotas: 4 active jobs, 128 total records, 64 MiB result JSON, 512 MiB total encrypted store. Locally configurable, no silent output truncation. Oversized results are not persisted; the status records `result_budget_exceeded` if possible. The underlying router's actual configured timeouts and result bounds still apply. Credential expiry can prevent a running operation from completing securely; this API cannot extend token lifetime or upstream timeouts. Async job execution is opt-in; normal direct tool calls are unaffected. Large result encryption, serialization and disk writes are synchronous on the event loop in this initial implementation; live latency/load benchmarking and worker I/O optimization remain pending. Cancellation is cooperative and a misbehaving upstream may delay shutdown. No automatic job expiry or remote task extension negotiation is implemented. Do not expose this module as an MCP tool without separate host integration and security review. MCP Tasks extension, HTTP polling endpoints, real OAuth verification and actual ChatGPT/Windows integration remain pending.

## Tests
19 fresh targeted tests; 82 targeted inherited tests. Actual local child process killed while a synthetic tool operation was in flight, followed by recovery without replay. Native result parity, ciphertext tampering, wrong key, permission isolation, scope reduction, revocation and re-enable, cancellation, progress, duplicate process lock and record capacity tested. These are controlled fixture operations, not real Blender/Unity/ChatGPT host execution. Earlier test results are historical unless rerun. No paid service added.
