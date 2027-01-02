# Origen MCP V64 release notes

Origen links ChatGPT and compatible MCP clients to a shared local catalog. Open ADD_MCP.cmd on Windows or run `node origen.mjs mcp` to connect a trusted server. All compatible discovered tools are available immediately. No per-tool selection, automatic execution or automatic result release is included. [Run the connection guide](CHATGPT.md).

- Two of the 26 base desktop operations, origen_find_tools and origen_request_tool, handle the general Hub catalog. Connected tools are searchable through those operations. They do not each consume a separate registration in ChatGPT.
- CHATGPT.cmd manages one private connection and restores its mode on relaunch. LINK_CHATGPT.cmd manages an optional foreground OpenAI tunnel profile. A manual JSON exchange and a dedicated owner HTTPS profile are available.
- SESSION.cmd adds draft recovery and optional provider fallback. Native scene requests support grid and ring layouts. Blender expression_copy creates editable shape keys from existing masks. Unreal identity_progress and prepare_identity cover readiness and a single eligible local step. Service-dependent stages remain manual.
- The Hub can connect trusted stdio programs and Streamable HTTP servers. Its size, credential, schema, result and permission limits are documented in CHATGPT.md.

## Validation and boundaries

The Linux tests use local fixtures, isolated homes, scripted operator approval, the MCP SDK, Chromium and Blender. The tests exercise two servers with overlapping names, live server registration and removal, pinned schemas, compatibility filtering, one-time results, IPC, offline project handoff and the direct stdio entry point with a 1,000-tool fixture. The native Blender example creates 27 independently editable meshes. The optional OAuth profiles use a real local ASGI stack with simulated upstream identity. Official tunnel-client init was exercised only on a disposable profile.

A live ChatGPT connection, tunnel polling, real provider authentication, paid model calls, external MCP providers, native Windows installs, Unity compilation, Unreal Engine and production MetaHuman work remain unverified. Test first with non-sensitive data and disposable projects. This release has no independent security audit, publisher signature or active release feed. Earlier audit files describe older versions.
