# 0.13.0 — Controlled execution

- Local-only registration/removal and listing of exact command recipes.
- Project identity binding, executable hash pin and pre-dispatch verification.
- MCP list/run tools with no model-controlled executable, arguments, cwd or env.
- Per-run dashboard approval; one command per gateway and shared project write lock.
- Minimal environment, stdin disabled, no implicit shell.
- Bounded output, status, stdout/stderr, exit code and elapsed time.
- Timeout, cancellation, emergency stop and configuration revocation; no automatic retry.
- Metadata-only audit status; dashboard execution count and active state.
- Config quarantine and project rebinding remove command recipes.
- 15 additional tests covering actual process execution, including Python and HTTP MCP approval.
- No claim of OS sandboxing, arbitrary terminal support, Windows process-tree isolation or real ChatGPT/Unity compatibility.
