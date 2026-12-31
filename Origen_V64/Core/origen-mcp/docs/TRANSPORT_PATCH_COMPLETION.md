# V0.21 — local transport, completions and exact code patches

This is a compatibility batch for the legacy MCP protocol (through 2025-11-25). It does not implement the 2026-07-28 stateless revision. The gateway continues to preserve approved upstream results within existing safety/size limits, with no intermediate AI. Do not expose the loopback service publicly.

## Local HTTP options

`node src/cli.mjs serve-http --config <local-config> --multi-session --notifications`

Set `ORIGEN_HTTP_TOKEN` locally to a strong random token as before. `--multi-session` allows up to four simultaneous legacy client sessions under the **same local owner**; default is one. The programmatic server accepts 1–8 sessions and idle expiry of 1 second–60 minutes (default 15 minutes). Each session has independent readiness, request ID tracking and cancellation. A DELETE ends only that session in multi-session mode. Single-session DELETE retains prior behavior of closing the gateway. Idle sessions without active calls or a live notification stream expire. Global request concurrency remains bounded. All sessions share the same gateway, upstream connections, approvals, workspace and permissions: **not tenant isolation**. A busy engine still allows only one upstream operation at a time. Cancellation can close that upstream connection. Never share credentials with another user.

`--notifications` enables optional standalone authenticated GET SSE streams for legacy `notifications/tools/list_changed`. One stream per session; requires initialized session, matching protocol, bearer token and SSE Accept header. The stream sends a heartbeat, bounds queued output, and closes on session deletion. No SSE replay, upstream GET listener, resource subscriptions, reverse requests or sampling. Notifications observed by the gateway are broadcast to the same-owner sessions; HTTP upstream unsolicited changes are not yet observed on a separate GET stream. Existing POST progress and response handling remains intact. Default GET remains 405.

## Completions

Merge into a reviewed server's `protocolAccess` object, alongside existing configuration:

```json
{"prompts":["scene-check"],"resourceTemplates":["mcpforunity://scene/{id}"],"completionRefs":["scene-check","mcpforunity://scene/{id}"]}
```

These are illustrative IDs; inspect actual engine metadata before granting access. Native `completion/complete` is forwarded over legacy stdio or HTTP only for exact references explicitly approved both in `completionRefs` and the relevant prompt/template list, with an upstream completions capability. Request argument and optional context are preserved; metadata allowlists still apply. Upstream completion result is returned unchanged within bounds. `origen_completion_complete` and `origen_resource_templates_list` provide tool-only fallbacks with original structured result and JSON text. Suggestions do not authorize reading expanded URI values.

## Exact project patch

`origen_project_patch` is exposed only for write-bound Unity projects. Read the file and SHA-256 first. Example tool arguments:

```json
{"path":"Assets/Scripts/Water.cs","expectedSha256":"<current 64-character hash>","edits":[{"before":"float speed = 1f;","after":"float speed = 2f;"}]}
```

1–32 ordered replacements, each requiring unique exact text in the current intermediate content. No fuzzy match or line-ending normalization. Existing 64 KiB write limit remains. The full resulting file and edits are shown in a local approval; a stale file hash aborts the write. The existing project lock, path restrictions and backup mechanism are reused. The local CLI restore remains available; no arbitrary terminal or new OS sandbox is provided. Unity may execute modified scripts, so review the patch before approval. File path checks are not OS isolation against hostile concurrent local actors.

## Validation and outstanding gates

Run `node --test tests/release21.test.mjs` and `npm test`. The targeted suite tests real loopback HTTP sessions, completion via a local synthetic child MCP and temporary project changes. Official SDK registry lookup failed again with EAI_AGAIN; no SDK dependency was installed. Actual ChatGPT Plus ordinary Chat Mode, Windows, Unity/Blender, modern MCP, OAuth, full schema validator, subscriptions, server-initiated requests, large artifacts, standard Tasks and dynamic terminal sandbox remain unverified or missing. See PROTOCOL_COMPATIBILITY.md and DESKTOP_BRIDGE_CHECK.md. Do not equate passing regression tests with complete MCP compliance.
