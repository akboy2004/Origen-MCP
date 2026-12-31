# V0.3.0 — 40 implemented changes

The following are individual feature improvements in this batch, not 40 independently certified product modules. The 30 new automated test cases exercise groups of related behavior. Dashboard presentation changes have API and JS syntax checks; browser rendering remains blocked in the build environment. No actual AI host, external MCP server, or Windows/macOS integration is certified.

| # | Change | Evidence |
|---:|---|---|
| 1 | Local configuration summary (`list`) without raw launch arguments | admin summary / CLI tests |
| 2 | Explicit configuration validation (`validate`) including missing file rejection | CLI tests |
| 3 | Remove disabled server with active-server guard | admin and dashboard tests |
| 4 | Clone server into disabled configuration without approvals | admin tests |
| 5 | Rename disabled server and clear prior identity policies | admin tests |
| 6 | Exclusive configuration backup; refuses overwrites | admin tests |
| 7 | Restore configuration with all servers quarantined and permissions cleared | admin and CLI tests |
| 8 | Project-specific profiles selecting individual servers, default-disabled | admin and CLI tests |
| 9 | Configuration diff showing added/removed/changed IDs and mode changes | admin tests |
| 10 | Reset server permissions and disable configuration | admin and dashboard tests |
| 11 | SHA-256 verification of bounded local artifact files | artifact tests |
| 12 | Standalone `.mjs` artifact staging; no auto-execution | artifact tests |
| 13 | Recheck staged artifact checksum and launch shape before starting process | tamper test |
| 14 | Reject directories, oversized files and symbolic links in artifact import | artifact tests |
| 15 | Diagnostics for missing executable and working directory | diagnostics test |
| 16 | Missing credential environment-variable detection without printing secret | diagnostics test |
| 17 | Warn on unpinned tool policy and unpinned executable/script | diagnostics test |
| 18 | Configurable per-server limits with typed bounds | config tests |
| 19 | Reject invalid launch argument sizes and NUL characters | config tests (NUL case) |
| 20 | Additional dangerous child-environment variable exclusions | environment test |
| 21 | Validate schema structure before exposure and quarantine unsupported schemas | schema and gateway tests |
| 22 | Escalate explicitly contradictory destructive/read-only annotations to approval | gateway test |
| 23 | Snapshot arguments before approval to prevent caller mutation | gateway test |
| 24 | Configurable single-use approval expiration | config/approval tests |
| 25 | Per-server call timeout and no automatic write replay | timeout test |
| 26 | Per-server handshake/discovery timeout | discovery timeout test |
| 27 | Per-server inventory/tool count limit | cooldown test |
| 28 | Per-server result-size limit | argument/result limit test |
| 29 | Per-server argument-size limit | argument/result limit test |
| 30 | Discovery failure cooldown and retry status | cooldown test |
| 31 | Runtime health: uptime, RSS, count, error count, latency and bounded recent p95 | metrics/API tests |
| 32 | Smart search by effective permission | smart filter test |
| 33 | Smart search offset and bounded result count | smart pagination test |
| 34 | Strict request ID type/size and concurrent duplicate-ID protection | request tracker test |
| 35 | Fail-stop malformed stdio framing and upstream JSON-RPC version validation | protocol tests |
| 36 | Pending-approval cancellation over stdio and HTTP | cancellation tests |
| 37 | Dashboard server/tool search, exposed/blocked filter and progressive inventory display | JS syntax check; UI test blocked |
| 38 | Metadata-only activity filtering and downloadable JSON from dashboard | log API tests; export UI not browser-tested |
| 39 | Dashboard runtime metrics and explicit local diagnostics | authenticated API tests; UI not browser-tested |
| 40 | Dashboard disabled-server removal/reset controls and explicit approval expiry display | API tests; UI not browser-tested |

Other changes: package version sync, help/docs, profile and staging setup guidance, stronger stream error handling, per-server busy/retry fields, compatibility caveats. No third-party binary was downloaded or installed; the staged-artifact test runs a synthetic standalone script only.
