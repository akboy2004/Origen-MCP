# V0.20 — legacy MCP compatibility upgrade

This release extends the 2025-11-25-era bridge. It does **not** implement the 2026-07-28 stateless protocol, official SDK migration, or Codex parity. No paid API is required by this gateway. Real ChatGPT Desktop and Unity/Blender testing must be performed locally.

## Configure approved Unity resources and prompts

In the locally reviewed server entry in config.json, add the following example fields (merge them into your existing server; do not replace its transport, tool pins or other settings). Restart the gateway after editing. Confirm exact identities using your installed engine version. This grants the gateway permission to retrieve the specified resources and prompts, including content the upstream may return; treat upstream as trusted executable code.

```json
{
  "protocolAccess": {
    "resources": ["mcpforunity://editor/state", "mcpforunity://scene/cameras"],
    "prompts": [],
    "resourceTemplates": [],
    "metadataKeys": []
  },
  "limits": {"callTimeoutMs": 300000}
}
```

- Native `resources/list`, `resources/read`, `resources/templates/list`, `prompts/list`, and `prompts/get` on stdio and local HTTP. Capabilities are advertised only when locally enabled. Catalogs aggregate bounded upstream pages and filter exact allowlists. Duplicate identities across enabled servers fail closed; no implicit wildcard expansion. Template listing does not grant permission to read arbitrary expanded URIs. List-level cursor and metadata are not preserved in the aggregate catalog. Resource/prompt result envelopes preserve the original contents/messages/metadata when within limits. No subscriptions or completion yet.
- Tool-only hosts can call `origen_resources_list`, `origen_resources_read`, `origen_prompts_list`, and `origen_prompts_get`. Their structuredContent contains the original result; the textual content is its JSON representation (not an AI summary). Host visibility is still host-dependent. The combined wrapper must fit the message budget.
- `metadataKeys` is an explicit local opt-in for exact `_meta` keys in tool definitions and requests. Review each key's meaning before approving; do not add credentials or privileged context. Tool approval binds approved request metadata as well as arguments. Progress tokens are generated per connection. Icons and unnegotiated extensions remain withheld. No extension UI execution is implemented.
- Legacy tool schema checks support a bounded subset of draft 2020-12: acyclic local `#/$defs/...` references and sibling constraints, `if`/`then`/`else`, `format` annotation (not format assertion), and the previous subset. Original tool definitions and hashes are preserved. Remote refs, recursive refs, arbitrary regex, other unsupported keywords and dialects remain rejected. This is not a complete JSON Schema validator.
- Opt-in `callTimeoutMs` is bounded to 900000 ms; default is still 60000. This does not extend a host's timeout or implement standard MCP Tasks. No automatic retry of interrupted writes.
- Unsafe integer-valued JSON numbers and nonfinite numbers are rejected on wire parsing rather than silently forwarded. JavaScript number representation still does not guarantee arbitrary decimal precision or byte-identical JSON serialization.
- For an HTTP engine requiring `X-API-Key`, set `apiKeyEnv` to the name of a dedicated locally defined environment variable. The key value is not written into the config. Existing loopback/HTTPS and redirect restrictions apply. Dynamic OAuth not implemented.

## Verification

Run `node --test tests/release20.test.mjs` for 13 targeted tests, including actual local child processes and HTTP. `npm test` runs all regressions. `npm run test:sdk` is an independent smoke test only when the reviewed SDK is installed. npm registry DNS resolution failed in the build environment; SDK migration not attempted with an unreviewed package.

## Remaining acceptance gates from V0.19 audit

| Audit item | V0.20 status |
|---|---|
| F01 actual ordinary Chat Mode | Pending Windows host test |
| F02 resources/prompts | Exact allowlist native forwarding and fallback tested; subscriptions, completions, template expansion pending |
| F03 schema | Partial subset expanded; complete validator/SDK pending |
| F04 metadata | Explicit allowlist tested; icons, extensions and UI negotiation pending |
| F05 modern protocol and reverse requests | Pending |
| F06 HTTP lifecycle and auth | X-API-Key supported; multi-session, GET push, OAuth pending |
| F07 long calls and artifacts | Opt-in timeout extended; task extension and larger artifact transport pending |
| F08 streaming/progress | Existing bounded progress maintained; full streaming and diagnostics pending |
| F09 numeric fidelity | Unsafe integers rejected; decimal/byte fidelity pending |
| F10 Codex-like local runtime | Existing controlled recipes; dynamic shell, patching and complete sandbox pending |
| F11 tool security | Existing pins and approvals maintained; actual OS containment pending |
| F12 dynamic tool catalog | Existing review required; real engine catalog and dynamic approval workflows pending |

Before using a real project, use the isolated bridge proof documented in DESKTOP_BRIDGE_CHECK.md, then test a disposable Unity scene. Do not expose this gateway publicly or grant arbitrary shell access while OS sandboxing is unverified.
