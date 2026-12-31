# V0.8.0 — protocol hardening and host verification

- JSON-RPC response envelope validation requires exactly one result or valid error, matching request ID, correct version and no method field.
- Stdio and HTTP use strict UTF-8 response decoding. HTTP JSON and SSE share final-response validation; unexpected content types and changed session IDs are rejected.
- Stdio upstream request and write-queue size limits prevent unbounded pending state or output buffering. Server-originated requests are not treated as list-change notifications.
- A 2 MiB cumulative per-server tool metadata budget applies across discovery pages. Configuration changes during refresh or after upstream dispatch stop the session. Already-dispatched actions may have occurred.
- Dashboard tool policy edits recheck the live configuration, including within the config lock, before accepting previously reviewed metadata.
- CLI server/config import reads use bounded regular-file handling instead of loading arbitrary files into memory.
- `host-kit DIRECTORY` generates a separate local proof plugin, absolute runtime configuration and one-time receipt target. It never installs the plugin, edits host settings or connects to upstream apps.
- Protocol matrix verifies four supported revision labels over both local stdio and HTTP subsets. No claim of official conformance.
- Bounded 1,000-call stability check with two synthetic servers and four reconnections. This is not a 24-hour soak or a real engine test.
- Optional real Linux containment smoke script reports missing Bubblewrap or unsuitable runtime as skipped; does not install or bypass security controls.
- Cross-platform CI includes protocol matrix and synthetic stability check; remote CI has not been run here.

Linux Node 22 automated suite: 157 passed, 1 Windows-only skipped, 0 failed (158 total). Actual host integration, Windows/macOS CI, native installer compilation, independent audit, latest official SDK, broader dependency resolver and public release are still gated. See RELEASE_PLAN.md.
