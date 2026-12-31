# Origen MCP V62 • Private acceptance report

**Decision on 30 December 2026 UTC** — Suitable for disposable local evaluation. Public distribution, production work and live connector acceptance remain open. The optional Windows launcher is unsigned. This is a developer self-review. No independent certification has been performed.

Read [Start here](START_HERE.md), [Studio](STUDIO_GUIDE.md), [migration and rollback](MIGRATION.md) and the [machine-readable report](V62_RESULTS.json). Use the V62 copies of modules that retain older filenames. Earlier release reports, prompts, timestamps and dependency inventories are historical. Generic sandbox path prefixes were removed from 21 historical text logs. The supplied V61 ZIP remains unchanged.

## What changed

- CONNECT shows Node, paths and setup state before one explicit confirmation. V62 uses a separate per-user profile and preserves the earlier version. Retirement keeps local files for inspection. Windows acceptance and a publisher signature remain outstanding.
- Studio expiry, claim recovery and cancellation now handle interrupted work more conservatively. Reviewed connections pin project, instance and tool metadata. Result review supports bounded structured output and labels omissions.
- Blender registers the F3 operator correctly from an external Text Editor script. Material overrides, detached copies, selection and quality warnings have expanded coverage. Unity and Unreal include stricter scene checks, copy and material handling, plus opt-in native acceptance procedures.
- The optional owner profile has compatible SDK locks, corrected issuer and client checks, scoped withdrawal and a local incident diagnosis. The actual cause of the earlier service error is unresolved.

## Capability matrix

| Area | What ran | What remains |
|---|---|---|
| Source and install | V61 CRC and both manifests passed. 640 files including the outer manifest. No newer user source or separate digest was available. V62 Linux terminal tests passed for Hindi and spaces, cancel, two installations, conflicts, pause, disconnect, reconnect, retirement and backup restoration. | Verify incoming digest independently. Repeat on Windows standard accounts and slow cold starts. |
| Windows | Rebuilt x64 PE twice with matching bytes. Checked headers and 12 simulated Win32 branches. WINDOWS_TEST.cmd exercises isolated setup, backup, changed settings, dashboard and OS checks. | Neither CMD nor EXE executed on Windows. ACLs, DPAPI, Job Objects, Sandbox, crashes, wrong account and host removal require native testing. This is a per-user launcher, with no MSI, updater or automatic dependency installation. |
| Desktop and client | 72/72 serial Node checks. Codex CLI 0.172.0-alpha.2 app-server listed 18 tools in a fresh home. Python SDK used that stdio configuration for ping, sample PNG, request and cancel. Original config restored exactly. Zero model turns. | Five snippets tested for structure only. Claude, Cursor, VS Code, Gemini, Ollama and actual cross-client handoff remain unverified. No provider limits are bypassed. |
| Gateway and Python | One full serial run of 475 gateway cases passed 474, failed zero and skipped native Windows DPAPI. Eight local protocol probes passed. Optional JS SDK legacy stdio passed separately. Python 3.12.14 ran 67 isolated modules with 948 successful executions and zero skips. Seven wheelhouse checks passed. | Executions can overlap across modules. The JS SDK check covers the legacy protocol only. |
| Reviewed editor calls | Eight synthetic status listeners and two reviewed write routes. Two actual Blender 4.3.2 processes ran purpose-built local MCP test servers. Synthetic approvals produced one box per scene at X = 250 and 750 mm. A call without approval and repeat collection were denied. | Test each real third-party server separately, including atomic target enforcement. The servers in this lab are test fixtures. |
| Blender on Linux | 16/16 native batch checks. External Text Editor, F3, confirmation, Undo and Redo passed with simulated keys in a real virtual-display Blender window. The legacy sphere preview rendered 151,826 PNG bytes and denied early and repeated collection. [Full measurements](Core/BLENDER62.md). | No physical keyboard test, target GPU measurement, Windows run or real character fitting. |
| Unity | C# syntax parsed. Added additive scene ownership, reload isolation, mesh and material fixes, and a native HDRP test script. | No compile or execution in Unity 6. Test resources, rendering, selection, colliders, Undo and reload using [the editor guide](Core/EDITORS62.md). |
| Unreal and MetaHuman | Python doubles tested level membership, tags, units, material rollback, cancellation, LOD, morph and solve guards. Seven routes checked. Two shape actions ran on synthetic geometry in Blender. | No Unreal editor, plugin, character or Identity solve ran. Native undo, tracked contours, solve geometry, eye, lip and finger quality require manual acceptance. No cloud upload, auto-rig or automatic Identity creation. |
| Dashboard | Linux Chromium 156.0.8078.79 at 320, 375, 768 and 1440 px. Keyboard, role assertions, 32-step scrolling, stale decision denial, two clients, lost release reply and offline export passed. Legacy dashboard also passed. | Visibility event simulated. Offline report re-read as HTML in isolation. Real screen readers, Firefox, WebKit, accessibility on phones and background throttling need tests. Mobile export contains counts only. |
| Owner | Nine new owner unit cases. FastMCP ASGI fixture registered 27 calls and exercised all six Studio calls plus three Node diagnostics. Synthetic OAuth grant, scoped denial, outage recovery, refresh rotation and replay, revocation, cancellation and one-time collection checked. | A private-state-free offline preflight refused to start as expected. Web and mobile login, provider MFA, public transport, revocation delay and the original -32603 incident remain unverified. See [owner checks](Core/OWNER62.md). |

## Security review and remaining risk

1. The installer verifies its inner manifest, checks supported private directory and regular-file conditions and refuses unexpected installed files or an altered registration. Use the external digest before running code. A local administrator, malicious same-user process, compromised interpreter or untrusted editor is outside the protection of these checks. Native Windows ACL results are pending.
2. Studio listens on a random IPv4 loopback port and checks Host, origin, fetch context and separate operator/editor bearer capabilities. The dashboard script clears its URL fragment. Keep launch terminals and original URLs private. The private session record is exclusively staged and renamed. Restart checks the old process, rejects unsafe records, cancels stale approvals and marks running edits uncertain. PID reuse or damaged records may block recovery. Inspect locally without deleting a live record.
3. Native approval lasts at most 120 seconds and one claim. Studio holds 32 tickets and preview holds 24 per 30-minute window. Earlier owner grant expiry applies. Eight simultaneous SQLite competitors yielded one claim. Withdrawal, metadata drift, stale sessions, output schema errors, abandoned responses and second collection are tested. An interrupted receipt cannot prove whether an edit ran. Inspect the real scene. There is no automatic replay. A pause cannot undo an in-flight editor action.
4. The eight diagnostic ports are independent from Studio pairings. Read-only labels cannot establish server behavior. A reviewed call checks the exact route, target, tool fingerprint and arguments before dispatch. An upstream server must enforce the project and instance itself. Native editor jobs use an engine slot and manual scene checks. Close other instances for native claims. Treat returned text and structured data as untrusted, including instructions and prompts. Review before release.
5. The paired-call budget is shared across processes, up to 12 requests per minute with 16,384 canonical argument bytes each. Text stops at 6,000 UTF-8 bytes. Structured objects above 12,000 canonical bytes are omitted rather than partially parsed. Omitted block counts and truncation flags are exposed. The Studio plan has 32 steps and 64 expanded actions at most.
6. The local event history retains up to 200 state transitions in SQLite. It is unkeyed and mutable by the local account. Owner audit storage and its independent key and checkpoints have separate requirements. Job expiry is processed on queue activity. SQLite pages, backups, retired folders, saved images and exports may retain private data. There is no guaranteed secure wipe. Keep local data out of support bundles and reconcile revocations before restoring state.
7. The Linux per-process limit check recognizes a reviewed read-only root without a separate /usr mount. For unmapped ownership it still requires the locally reviewed prlimit binary hash, safe ownership conditions and read-only ancestor mounts. These limits apply per process. They do not provide aggregate containment. The optional Bubblewrap integration check skipped because this host lacked its required system Node installation. No cross-host pin was distributed.

## Dependencies and licenses

The desktop uses built-in Node modules. The nested Node gateway retains its [MIT license](Core/origen-mcp/LICENSE) and [third-party notices](Core/origen-mcp/THIRD_PARTY_NOTICES.md). Desktop acceptance used Node 24.22.3 on Linux. Use a supported patched Node 24 LTS for evaluation and repeat checks if the version changes.

The separate owner profile uses FastMCP 4.2.9 with MCP 2.4.1. [Linux CPython 3.12 inventory](Core/owner62-wheels.json) covers 64 wheels. [Windows x64 CPython 3.12 inventory](Core/owner62-win312.json) covers 65. Each inventory records wheel filename, version, SHA-256, license metadata and PyPI advisory IDs. Matching .txt files are pip hash locks. The .in file is only an input. All selected wheel bytes were checked against PyPI version metadata and yanked status, then rehashed against both inventories. Linux installed from an offline wheel directory with required hashes and passed pip check. Windows downloads were inspected only. Wheels, Python environments and development test dependencies are excluded. Older Python fixture clients using SDK 1.x run separately.

**Open advisory.** Both inventories include Pillow 13.0.0. [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) concerns integer overflow in ImageMath divide or modulo on crafted data. No fixed version was listed at the check. No use of those operations was found in this source. Keep the preview contract limited to validated PNG, avoid arbitrary image processing and reassess the dependency before deploying. A PyPI metadata scan cannot establish the absence of vulnerabilities or license obligations.

Keep this release private. For a future public release, MIT offers a shorter permissive grant. Apache-2.0 adds an explicit patent grant, termination terms and additional notice requirements. Neither settles the rights to contributed code, SDKs, engine assets or branding. Retain existing notices and obtain a package-wide rights decision and independent review before publishing.

## Performance and repeatability

| Measurement | Observed on this Linux host |
|---|---|
| Three independent fresh registrations, excluding human input | Median 1,734.08 ms. Check median 1,579.01 ms. Reinstall median 1,627.79 ms. Child CPU times are included in the JSON. |
| 1,000 synthetic upstream tools | Initial discovery 617.41 ms. Search p50 74.90 ms and p95 203.28 ms. Sample RSS 103.3 MiB. Initial definition size went from 233,272 to 1,318 bytes. This measures bytes only. |
| Two concurrent synthetic servers, 5,000 rounds | 10,000 checked responses, 49 reconnects, 20.639 s, sampled Node peak RSS 65.9 MiB. |
| Same test with 70 ms pacing | 10,000 responses, 49 reconnects, 369.510 s, sampled peak 59.7 MiB. This is a short stability run. |
| Blender batch | Final 48.675 s under contention and 295,336 KiB peak process RSS. An earlier 16-case run took 6.034 s. No VRAM observation. |

There is no measured manual workflow comparison, long overnight soak, gigabyte-scale asset acceptance or benchmark on the target i5, 16 GB RAM and 4 GB GPU. Timing depends on host load.

## Failures, reruns and skips

- The historical V61 gateway run had seven failures and a native skip. V62 ran the full suite serially after reviewing the host launcher and read-only mount layout. All runnable cases passed in one run. Existing security limits and operation timeouts were retained. This result does not isolate the cause of every earlier failure or prove parallel-load stability.
- While Core changed, the first desktop runs passed 68/70 and 65/70. The installer rejected drift and one temporary setup failed. Early profile, Codex and targeted installation checks also failed. The frozen manifest passed 70/70, then two expanded 72/72 runs. One terminal harness assertion read the previous buffer too late. The corrected final test passed. All three full Python runs passed.
- The first Blender UI attempt missed the F3 operator. The Text Editor exposed a virtual path on three later attempts. Both adapter issues were corrected and the actual UI rerun passed. Website rendering initially required an unavailable denoiser. The final CPU test render used 48 samples with denoising off.
- Initial Studio browser tests hit a restricted local file navigation, an ambiguous control, a refresh race and a CSP-incompatible polling expression. The corrected harness checked the actual downloaded report contents, used scoped selectors and isolated response handling, and passed in Chromium. Firefox could not launch in this restricted environment and WebKit lacked native libraries. The optional JS SDK check initially skipped, then passed in isolation with client 2.6.0.
- Four additional native Windows Job tests skipped on Linux. The gateway DPAPI skip is counted separately. The owner preflight returned exit 2 because the temporary account had no real settings, pins, grants or keys. It was deliberately left unprovisioned.

## Reproduce without a live account

Use a disposable account and an unchanged extraction. From Core run the following in a shell that expands globs with prerequisites installed. Review system binaries locally. Never copy a binary pin from another machine. For rootless Linux use ORIGEN_PRLIMIT_SHA256 only for your own independently reviewed system executable. Keep the SDK 1.x regression environment separate from the owner hash lock.

```sh
node --test --test-concurrency=1 checks*.test.mjs ui61.test.mjs
node v52_local_test.mjs
python -B regression_acceptance.py
python -B profile61.py .
python -B codex61.py
python -B browser62.py
node editors/paired_lab62.mjs
cd origen-mcp
node --test --test-concurrency=1 tests/*.test.mjs
python -I tests/wheelhouse_test.py
python -B tests/browser-smoke.py
node scripts/benchmark.mjs
node scripts/soak.mjs 5000
```

From the outer folder run `python -B benchmark62.py` on Linux or `node soak62.mjs 5000` for the paced check. The profile harness uses pexpect. The Codex test requires the local Codex CLI and Python SDK. Chromium checks require Playwright and the system browser. The paired lab requires a trusted Blender installation. The legacy render test is `node acceptance62.mjs ABSOLUTE_BLENDER_PATH REVIEWED_BINARY_SHA256` from Core. Follow the separate editor and owner guides for the other acceptance procedures. Archive verification is reported outside the ZIP to avoid self-referential hashes.
