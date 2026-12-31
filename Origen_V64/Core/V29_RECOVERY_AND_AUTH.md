# V29 — Cross-session task recovery and opaque-token introspection

## Delivered
- `task_recovery.py`: an optional trusted-host recovery registry layered over the V28 `ExtensionGateway`. Within an authorized task scope, `await registry.remember(scope)` returns an opaque local recovery handle. In a fresh authenticated request, `await registry.poll(verify, handle, protocol=VERSION, extensions={TASK_EXTENSION}, dispatch=trusted_dispatch)` returns the native upstream `tasks/get` result, unchanged. Only a task ID observed in an authorized live scope can be registered. The registry stores encrypted metadata, not credentials, arguments, results, or a callable. It binds the record to issuer/subject/client identity (HMAC), reviewed route/config/receipt, protocol and locally selected upstream deployment epoch. Refreshed credentials for the same identity must still pass current permissions. `forget()` deletes a local record without cancelling the upstream task.
- AES-GCM with a dedicated operator-provided persistent 32-byte key, domain-separated owner binding, bounded record size/count, explicit TTL, atomic replacement, exclusive OS advisory lock. Use a private local directory and private Windows ACL. Keep the key separate from the records. Expired/invalid records are not accepted; capacity cleanup is a local operator responsibility (close the registry first). A missing key cannot be recovered. Re-enabling a previously disabled identity can allow that same identity to recover a still-valid record; permanently remove records or change the deployment epoch if access must not be restored. Local storage tampering is detected but rollback of an entire valid encrypted file is not prevented.
- Recovery is intentionally read-only across requests: it never reissues tools/call, tasks/update or tasks/cancel. It is conditional on an upstream with independently durable, unique task IDs and stable authorization across sessions; a normal per-process STDIO upstream is not assumed durable. The operator must review and attest this and rotate the epoch on deployment/credential namespace changes. Host must negotiate capability, bind trusted dispatcher and upstream credentials, respect polling intervals, and map local handles to protocol responses if needed. If the gateway dies before remember() commits, it cannot recover an unregistered task. Existing V28 same-scope updates/cancellation remain unchanged.
- `oauth_introspection.py`: optional strict RFC 7662 HTTPS introspection adapter returning the existing `VerifiedAccess` type. Locally configured endpoint and confidential resource credentials; TLS verification, no redirects, environment proxy or token cache, timeout and bounded response. Exact issuer/audience, active boolean, bearer type, expiry, not-before/issued-at (when supplied), client/subject and scope checks; rejects sender-constrained tokens, duplicate JSON fields and oversized responses. The host must review that the provider returns active responses only for access tokens (not refresh/ID tokens); `token_type_hint` alone does not enforce this. Use a dedicated reviewed endpoint and credentials; provider must support the stricter response profile. No arbitrary remote endpoint parameters. The actual provider and endpoint have NOT been tested; GitHub/FastMCP may not implement this profile. This is not an authorization server, PKCE implementation, or replacement for the existing OAuth gateway.

## Integration sketch (trusted local host code only)

```python
from task_recovery import TaskRecovery
from protocol_extensions import VERSION, TASK_EXTENSION
# gateway is an already reviewed ExtensionGateway; key supplied securely by local host.
# durable_upstream_reviewed must reflect actual upstream review, not automatic detection.
with TaskRecovery(gateway, private_directory, key,
                  upstream_epoch=reviewed_deployment_epoch,
                  durable_upstream_reviewed=True) as registry:
    async with gateway.tool_task(verify, tool, args, protocol=VERSION,
                                extensions={TASK_EXTENSION}, dispatch=dispatch) as scope:
        if scope.task_id is not None:
            handle = await registry.remember(scope)
    # A later verified request can reopen the registry and poll with the same handle.
    result = await registry.poll(fresh_verify, handle, protocol=VERSION,
                                 extensions={TASK_EXTENSION}, dispatch=dispatch)
```
Never expose the key, verifier, dispatcher, epoch selection or underlying session as remote tool inputs. Example is conceptual host integration, not a standalone runnable program. Caller must explicitly negotiate extension support; guard immediate-result branch separately.

## Evidence
`V29_TESTS.txt`: 21 new tests + 14 inherited V28 protocol tests, 35 passed. `V29_REGRESSION.txt`: 140 inherited tests passed, including those same 14 protocol tests. 161 distinct tested cases (175 total executions). Tests use controlled upstream and HTTPX MockTransport fixtures, actual local AES-GCM storage and reopened registry. No real remote introspection server, SDK, Windows host, upstream durable task or ChatGPT client was exercised. Prior full suite not rerun. Existing Python source unchanged; see package hashes. No paid service added.

## Remaining release blockers
Actual Windows host and original OAuth gateway source, provider-specific token/session/PKCE validation, actual SDK v1/v2 protocol binding, remote task update/cancel after reconnect with safe uncertainty handling, native Apps rendering, public tunnel/endpoint verification, Windows editor containment, performance and security acceptance. No production approval and no change to V1.

References: https://www.rfc-editor.org/rfc/rfc7662 ; https://tasks.extensions.modelcontextprotocol.io/specification/2026-07-28/tasks
