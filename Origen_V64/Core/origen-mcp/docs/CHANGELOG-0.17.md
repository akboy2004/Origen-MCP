# 0.17.0 — execution tracking and recovery

- Explicit local opt-in for project-bound upstream call metadata journal; disabled by default.
- Start receipt written before upstream dispatch; configuration, cancellation and tool identity rechecked after persistence.
- Separate exclusive completion receipt with conservative status classification.
- Read-only MCP list/read tools and local CLI toggles/read/list; no argument, source or output storage.
- Pending/interrupted operations survive process restart without automatic replay.
- Original structured results, images and RPC errors retained; receipt errors never substitute for a successfully received upstream result.
- Bounded storage, private directory checks, binding validation and explicit partial inventory.
- Tests for interruption, restart, CLI opt-in, pagination, corruption and unchanged results.

No native OS sandbox, automatic correction loop, real game engine testing or ChatGPT host verification is added in this release. See EXECUTION_RECOVERY.md.
