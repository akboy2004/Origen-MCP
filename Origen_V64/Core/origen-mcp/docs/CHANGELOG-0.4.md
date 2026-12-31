# V0.4.0 — 40 implemented improvements

These are individual changes, not 40 independently validated integrations. All 53 prior tests plus 23 additional tests pass on Linux. Dashboard UI changes are code/API tested; visual browser verification and actual ChatGPT/Blender/Unity/Unreal/Godot testing remain pending.

| # | Change | Evidence |
|---:|---|---|
| 1 | Unique upstream progress token per request | stdio upstream test |
| 2 | Ignore unrelated upstream progress tokens | stdio upstream test |
| 3 | Validate downstream progress token type/size | progress tests |
| 4 | Reject invalid and non-monotonic numeric progress | progress tests |
| 5 | Cap progress events to 100 per request | progress tests |
| 6 | Strip untrusted progress messages | progress tests |
| 7 | Forward stdio progress using host request token | downstream stdio test |
| 8 | Parse HTTP SSE progress from upstream | upstream HTTP test |
| 9 | Stream progress and final result in downstream HTTP POST SSE | downstream SSE test |
| 10 | Best-effort upstream stdio cancellation and close | cancellation test |
| 11 | Best-effort upstream HTTP cancellation with exact request ID | cancellation test |
| 12 | Close failed HTTP call connections, no automatic replay | HTTP failure test |
| 13 | Dashboard numeric active-operation progress and clearing | progress state test |
| 14 | Bind CLI gateway to reviewed exact config bytes | config guard test |
| 15 | Detect creation of previously absent configuration | config guard test |
| 16 | Reject removed, unreadable or changed config on guarded operations | config guard test |
| 17 | Prevent new dispatch after config revocation | config guard test |
| 18 | Recheck config after local approval | post-approval revocation test |
| 19 | Apply config guard to dashboard status and approval decisions | dashboard API/code |
| 20 | Multi-file manifest and entrypoint validation | bundle tests |
| 21 | Reject traversal, absolute paths and invalid portable filenames | bundle tests |
| 22 | Reject Windows reserved names and alternate data stream syntax | bundle tests |
| 23 | Reject file case collisions and file/directory collisions | bundle tests |
| 24 | Refuse symlinks in bundles | bundle tests |
| 25 | Bound bundle file count, depth, file size and aggregate size | bundle validation code |
| 26 | Require exact declared file inventory | bundle tests |
| 27 | Verify all file SHA-256 hashes | bundle tests |
| 28 | Stage bundle into private, disabled configuration | staging tests |
| 29 | Reverify staged bundle and exact launch configuration | tamper test |
| 30 | Preserve bundle pins in disabled clones and diagnostics | staging test |
| 31 | Blender, Unity and custom installed-server setup recipes | recipe tests |
| 32 | Unreal and Godot configuration recipes | recipe tests |
| 33 | Playwright, Filesystem and Git setup recipes | recipe tests |
| 34 | Validate recipe paths, required environment and connection shape without launching | recipe tests |
| 35 | CLI recipe add, list and check | recipe code / CLI checks |
| 36 | Authenticated dashboard recipe API and reviewed configuration preview | dashboard API test / UI code |
| 37 | Real local stdio handshake and diagnostic probe with isolated config | probe test |
| 38 | Opt-in configured-server probe and failure reporting | probe test |
| 39 | Versioned portable installer with verified copies, no overwrite | portable installer test |
| 40 | Installed-source probe and local manifest integrity checks | portable installer test |

Limits: latest official SDK and current 2026 wire protocol are not integrated. Best-effort cancellation does not undo changes. No third-party downloads, dependency resolver, native installer, OS sandbox, credential vault or production certification is included. User-specific real application tests remain open.
