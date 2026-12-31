# V0.10.0 — release boundary hardening

- Reject malformed HTTP UTF-8, invalid JSON-RPC request envelopes and missing protocol versions.
- Accept case-insensitive JSON media types with charset parameters.
- Return bounded JSON-RPC internal errors with matching request IDs, without leaking exception details.
- Bound HTTP response envelopes, SSE queued output and stdio output buffers.
- Reject invalid, empty and oversized pagination cursors before exposing a tool catalog.
- Classify explicit failed or unknown JSON probe evidence as failure.
- Validate TAP counters and distinguish partial regression runs from complete passes.
- Preserve private package status, pinned tool permissions, all previous source modules, and documented protocol support.

Local Linux test suite: 179 tests, 178 passed, 1 Windows-only skip, 0 failed. Ten new regression tests. The full release checker records partial regression, five passing checks and one skipped Linux containment check. No actual Windows, ChatGPT Desktop, engine or independent audit claim. No new public release or official SDK migration.
