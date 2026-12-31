# 0.16.0 — Engine coordination and discovery diagnostics

- Add project-scoped selected-engine inspection and paginated approved original tool definitions.
- Add multi-engine planning preflight (maximum eight steps): exact server/route matching, effective permission, schema, argument size, fingerprint and busy-state checks.
- Preserve bounded original discovery RPC error data in memory; report oversized discovery errors explicitly. Generic transport failures remain sanitized; error payloads are not added to audit logs.
- Maintain direct execution and unchanged supported MCP results, including structured JSON, image bytes and original tool errors. Planning never calls engine tools or grants approval.
- Add ten automated tests, including a real local stdio connection through the gateway to two independent synthetic game-engine processes.
- No real ChatGPT, Unity, Blender or Windows host verification in this release. No automatic multi-step execution, sandbox expansion or SDK migration claimed.
