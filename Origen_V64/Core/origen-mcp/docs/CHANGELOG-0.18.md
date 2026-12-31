# 0.18.0 — Visual feedback

- Dedicated capture-folder listing, exact capture-ID read and bounded wait.
- Original PNG bytes and SHA-256 preserved over real local MCP transports.
- Explicit stale/mismatched/malformed/oversized image errors, PNG structural and chunk CRC validation.
- Cancelable wait and configuration guard; no automatic capture or command retry.
- Optional manually installed Unity Game View capture example (Unity compilation/runtime not tested here).
- Backward-compatible existing project image and upstream passthrough behavior.
- Added 12 visual handoff tests. See VISUAL_FEEDBACK.md for limits and host requirements.
