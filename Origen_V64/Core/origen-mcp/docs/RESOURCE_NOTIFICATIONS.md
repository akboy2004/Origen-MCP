# Resource subscriptions and notifications — V0.22.0

Scope: legacy negotiated MCP revisions through 2025-11-25. No claim of 2026-07-28 compatibility, which replaces the legacy subscription flow with `subscriptions/listen`.

## Enable locally

Edit the reviewed server config while the gateway is stopped. The URI below is illustrative; verify the actual resource listing before authorizing it. Add this object to an existing reviewed stdio server:

```json
"protocolAccess": {
  "resources": ["mcpforunity://editor/state"],
  "subscriptions": ["mcpforunity://editor/state"],
  "prompts": ["scene-check"],
  "metadataKeys": []
}
```

Each subscription URI must also be in `resources`; duplicate/ambiguous identities across enabled servers are rejected. Subscription opt-in is stdio-only. No wildcard or automatic permission expansion. A host can send `resources/subscribe` with `{"uri":"mcpforunity://editor/state"}` after initialization, then re-read that resource on `notifications/resources/updated`. `resources/unsubscribe` uses the same URI. The actual upstream success response or RPC error is retained within size bounds. Explicitly approved metadata is preserved; unreviewed notification metadata is omitted. Duplicate subscribe and unmatched unsubscribe are rejected locally. At most 128 active subscriptions per gateway, plus existing per-engine concurrency and timeout rules.

Native stdio hosts receive resource/prompt list-change notifications from eligible stdio upstreams declaring the corresponding capability. For HTTP, run `node src/cli.mjs serve-http --notifications` with the existing local bearer token setup; use a single initialized client and open its authenticated GET SSE stream before subscribing. Do not use `--multi-session` for subscriptions. Catalog change notifications can still be broadcast among same-owner sessions when enabled. No server push to a tool-only host that lacks native notification support; it can continue polling the existing read tools.

## Reconnect and limits

No persistence or automatic replay. A lost upstream connection invalidates its subscriptions on reconnect; explicitly re-subscribe. HTTP session disposal clears its subscriptions and closes the associated upstream connection. No SSE replay: events during a disconnected notification stream can be missed, so re-read after reconnect. Updates emitted before subscription acknowledgment may be missed. Unknown outcome after a subscription error closes the upstream connection and discards that server's subscription state. Local policy checks precede calls and notification forwarding. An excessive pending notification backlog closes the offending connection. Stdio server-initiated `ping` is answered locally; sampling, elicitation, roots and other reverse requests remain unsupported.

## Verification

`node --test tests/release22.test.mjs` exercises real synthetic stdio child processes and native downstream stdio/loopback HTTP. Actual Unity, ChatGPT, Windows, upstream HTTP notifications, latest MCP SDK, and latest protocol still require verification. Official SDK registry lookup failed with EAI_AGAIN in the build environment. No external package was installed.

References: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/schema/2025-11-25/schema.ts and https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/schema/2026-07-28/schema.ts .
