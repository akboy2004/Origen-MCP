# V0.25 — Advanced compatibility (local preview)

This is a combined upgrade of V0.24, not a claim of complete MCP conformance or Codex parity. Existing configurations use the legacy protocol by default. Use a disposable project and verify the desktop connection before making real game changes.

## Connection and protocol selection

Use `node src/cli.mjs` followed by commands below, with `--config PATH` for a separate test configuration. The local dashboard displays approvals. Follow `DESKTOP_BRIDGE_CHECK.md` first for the actual host proof. The desktop host must independently support local MCP tools; no paid model API is required by the gateway. A plugin ZIP alone does not establish entitlement or actual ChatGPT connectivity.

- `protocol-era ID modern-http --reviewed`: opt in to a reviewed upstream HTTP server implementing the 2026-07-28 protocol. It uses stateless discovery, per-request capabilities and routing headers. `protocol-era ID legacy --reviewed` restores legacy mode and disables modern task/input opt-ins. Restart clients after changing configuration. Modern HTTP does not silently downgrade or replay calls.
- `serve --modern` or `serve-http --modern`: explicitly enable the downstream 2026 core subset. The latter is authenticated loopback HTTP. Legacy remains default. Native modern subscriptions, native task/MRTR forwarding, and full extension negotiation are not implemented. Tool-based adapters below remain available to compatible hosts.
- `host-callbacks ID both --reviewed`: opt in to legacy local stdio sampling and form elicitation; alternatives `sampling`, `elicitation`, `off`. Host must advertise the corresponding capability. Both request and response require local approval. No URL elicitation, tool-enabled sampling, HTTP callbacks or automatic answers. Treat host and server data as untrusted.

## Long-running modern operations

- `modern-tasks ID on --reviewed`: opt in to the upstream Tasks extension, only when advertised. A tool result containing a task becomes a gateway handle plus original structured upstream response. `origen_task_get`, `origen_task_update`, `origen_task_cancel` operate on that handle. Cancellation is cooperative; no automatic replay. Handles live in memory only, up to 64 and at most one day (or upstream TTL); restart loses them. Same local owner only. Inspect actual project state before resuming uncertain operations.
- `modern-input ID on --reviewed`: form-only input continuation of modern tool calls. `origen_input_continue` accepts explicit answers and the locally generated handle. The original arguments and opaque upstream state are preserved. Each continuation is approved; handles are single-use, at most eight rounds, five minutes, 16 pending. Task form input uses `origen_task_update`. No automatic answers, URL elicitation, modern sampling or native downstream MRTR. Task wrappers preserve original JSON in structuredContent; the host may expose only text, so verify its actual display/visibility.

## Larger artifacts

With a locally bound project, publish reviewed artifacts under `Assets/OrigenArtifacts`. Use `origen_artifact_info` to get whole-file SHA-256 and size, then `origen_artifact_chunk` with path, offset, length and expectedSha256. Maximum 16 MiB per artifact and 256 KiB per chunk. Decode Base64 in offset order, validate chunk and full SHA-256. Content is exact bytes, not an image preview. Each read revalidates the file; changed files are rejected. The normal RPC message size ceiling remains 2 MiB. Do not export secrets or private project data. Host context limits still apply.

## Restricted OAuth acquisition

Disable the reviewed HTTP connection and bind its existing encrypted vault first. Create a local JSON profile with `issuer`, `authorizationEndpoint`, `tokenEndpoint`, `clientId`, `resource`, `scopes` (array), optional `redirectPort`. All endpoint/resource URLs must be reviewed HTTPS URLs without query or fragment; auth/token endpoints must share issuer origin, resource must exactly match the configured MCP URL. Provider must support a registered public client, loopback redirect and issuer response parameter. For a fixed registered port use `redirectPort` and `http://127.0.0.1:PORT/origen/oauth/callback`.

Run `oauth-acquire ID PROFILE --reviewed` (add `--replace` only to replace an existing vault token). Open the printed authorization URL in your own browser, review and consent. Uses S256 PKCE, state/issuer check and loopback callback, no HTTP redirects; stores only the bearer access token in the existing encrypted vault. No automatic provider discovery, client registration, token refresh, step-up or retry. Real provider verification remains required. Reacquire expired tokens manually. Never put access tokens in configuration, screenshots or chat.

## Release blockers

- Official MCP SDK installation and independent SDK conformance: registry DNS EAI_AGAIN. Dependency-free protocol subset and internal schema engine are not full SDK or JSON Schema 2020-12 implementations.
- Complete native modern extension support, native downstream Tasks/MRTR/subscriptions, HTTP server-initiated requests, persistent task handles, full OAuth lifecycle remain incomplete.
- Windows/macOS OS-level process isolation, complete process-tree cleanup, and actual Windows installer compile/test are not verified. Dynamic command approval and project working directory are **not** OS sandboxing. Do not run arbitrary untrusted code. Linux containment requires separately installed Bubblewrap and a real isolation check.
- Actual ChatGPT normal Chat Mode, Windows PowerShell, Unity and Blender engine calls, model visibility of structured results and images, browser UI, cross-platform testing and independent security review are pending. Synthetic and loopback tests do not establish these.
