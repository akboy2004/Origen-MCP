# V0.24 — Long-running requests and local root discovery

## Opt-in timeout extension

Legacy MCP upstream tool calls retain their existing fixed timeout by default. Set a server's `limits.callTimeoutMs` to the idle timeout and `limits.maxTotalTimeoutMs` to the absolute maximum to enable progress-based extension. Both values are milliseconds, at most 900000 (15 minutes), and the maximum must be at least the idle timeout.

Example reviewed local configuration (merge with existing limits; the `limits` CLI replaces the entire limits object):

```json
{"callTimeoutMs":60000,"maxTotalTimeoutMs":900000}
```

```powershell
node src/cli.mjs limits unity '{"callTimeoutMs":60000,"maxTotalTimeoutMs":900000}'
```

Restart the host. Only increasing, finite, nonnegative progress with the matching request token and a valid optional total resets the idle timer. Stdio and POST HTTP SSE support this behavior. The monotonic absolute cap still applies. Discovery and other calls keep their existing fixed timeouts. A missing progress stream cannot extend the timeout. The existing 2 MiB response/wire and SSE total-byte limits still apply. The ChatGPT host may impose a shorter timeout; no host limit is bypassed.

Timeout sends best-effort cancellation and closes the upstream connection; this does not guarantee that an engine stopped or rolled back. Never replay a state-changing call blindly. Original tool results and error payloads continue to follow existing forwarding and safety policy.

## Legacy roots callback (trusted local stdio only)

After binding a Unity project, explicitly review whether the selected local MCP server may learn the absolute project path:

```powershell
node src/cli.mjs share-project-root unity on --reviewed
```

Disable with `share-project-root unity off --reviewed`. Restart clients after any change. Replace `unity` with the actual configured server ID. This setting defaults off, is not inherited by clones, and is cleared on project bind/unbind, rename or quarantined restore. It cannot be enabled for remote HTTP servers. The gateway advertises `roots` only when the local project opt-in is configured and responds to `roots/list` only during a single eligible originating upstream call. The reply is limited to the bound project file URI; the config guard and directory identity are rechecked. There is no root list change subscription. This is path discovery, not filesystem containment or an authorization grant. Do not enable it for untrusted executables.

## Validation boundaries

Node synthetic child processes and local HTTP SSE fixtures exercise timeout extension, hard cap, cancellation, original payload integrity and root callbacks. The official SDK migration, modern MCP 2026 protocol, sampling/elicitation, standard Tasks extension, actual ChatGPT normal Chat Mode, Unity/Blender, and Windows sandbox are still unverified or unimplemented. No claim of full protocol conformance or Codex parity.

References: https://ts.sdk.modelcontextprotocol.io/v2/clients/calling ; https://ruby.sdk.modelcontextprotocol.io/server/roots/
