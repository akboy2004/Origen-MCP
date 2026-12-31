# V0.26 — Reviewed credential rotation and persistent task recovery

Local preview; not full MCP conformance or Codex parity. V0.25 defaults remain unchanged. No automatic command replay, intermediate AI or output summarization. Use a disposable Unity project until the real desktop and engine integrations are independently verified.

## Schema compatibility
The bounded local validator now supports `prefixItems`, `contains`, `minContains`, `maxContains`, `propertyNames`, `dependentRequired` and `dependentSchemas`, including bounded acyclic local `$defs` references. The original tool schema is exposed, not the expanded validation copy. Remote and recursive references, regex (`pattern` and `patternProperties`), dynamic references and unevaluated vocabularies remain unsupported and fail closed. This is not a complete 2020-12 implementation. `format` remains an annotation, not an assertion. The official SDK and Ajv 2020 validator are not installed; no automatic external dependency installation.

## Explicit OAuth refresh rotation (optional, local only)
Follow the reviewed profile requirements in `ADVANCED_COMPATIBILITY.md`. Public clients must use refresh-token rotation or sender-constrained refresh tokens (RFC 9700 §4.14.2). This release implements only the former, requiring a new refresh token on each exchange. Verify provider rotation support yourself. Use the passphrase vault, not DPAPI, for the new version-3 bundle. Set the master passphrase through the supported local environment mechanism, not command line or chat. Stop clients and disable the upstream server before credential acquisition or rotation.

```
node src/cli.mjs oauth-acquire ID PROFILE --reviewed --store-refresh --config PATH
node src/cli.mjs oauth-refresh ID PROFILE --reviewed --config PATH
```

Use `--replace` on acquisition only when intentionally replacing an existing readable vault. A single encrypted authenticated bundle binds the access/refresh pair and profile hash to the configured server ID and URL. The access expiry is enforced when known. Only the access token is sent to MCP. An exclusive local writer lock prevents cooperating CLI writers from racing. The previous refresh token is consumed locally before the exchange; network failure, invalid response, a nonrotating provider, or an interrupted write requires reauthorization. Never automatically retry. A stale vault lock requires local investigation (ensure no writer is running before removing it). No client secrets, auto-refresh, refresh in a running gateway, discovery, DPoP, step-up auth, or real provider validation. The version-1/2 legacy token vault behavior remains supported, including DPAPI bearer storage; v3 is not readable by older releases. Keep backups private and avoid rolling back to a consumed refresh token.

## Persistent task receipts (optional)
Bind an actual Unity project as documented, then opt in:

```
node src/cli.mjs task-recovery on --reviewed --config PATH
```

Enable the reviewed modern upstream Tasks extension as before. Restart clients after configuration changes. Task IDs and configuration fingerprints (not raw code, arguments, credentials, or results) are stored in private project backups as `task-<handle>.json`. These are sensitive local metadata; keep backups private. At most 1,000 records; archive expired receipts locally if needed. The original task result is forwarded in structuredContent. If receipt storage fails after upstream dispatch, a visible warning says the handle is session-only.

After restart, call `origen_task_receipts`, choose a known handle, and call `origen_task_recover`. The gateway checks the full configuration fingerprint, project identity, expiry, same server, extension negotiation, duplicate handle and local approval. It sends only `tasks/get`; never replays `tools/call`. A successful poll rebinds the handle for subsequent supported task operations. The original upstream status/result is preserved in structuredContent. Recovery does not guarantee the upstream task still exists, and upstream authorization must still be enforced. Receipts are local-owner metadata, not cryptographic proof of engine state. Original TTL bounds recovery; upstream can reject or shorten it. Native downstream Tasks and persistent multi-round form state are not implemented. Disabling recovery leaves existing receipts on disk; rebinding/restoring configuration clears the opt-in.

## Unverified release gates
Official SDK and dependency installation blocked by registry DNS; actual Windows/macOS containment, PowerShell, real provider, actual Unity/Blender and ChatGPT normal Chat Mode, Windows installer build, 24-hour real workload soak and independent security audit remain unverified. Dynamic execution is not OS isolation. See release check JSON and regression logs. Do not publicly release as production-ready.
