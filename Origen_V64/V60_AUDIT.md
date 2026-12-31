# Origen MCP V60 audit

**Private test build · 29 December 2026**

Local desktop connection is the intended entry point. Live remote deployment has not been cleared. Start with [the two-step guide](START_HERE.md). Use [the operator guide](ADVANCED.md) for editor and OAuth controls. Machine-readable evidence is in [V60_RESULTS.json](V60_RESULTS.json). Previous V52–V59 reports inside Core describe previous builds.

## What changed

| Area | Finding and fix | Evidence |
|---|---|---|
| Installation | The V59 archive and installer still targeted V56. The new installer registers origen-v60 in a separate folder. CONNECT.cmd accepts Y, M or cancellation. CHECK.cmd and OPTIONS.cmd are separate controls. | Temporary Codex home, prior config restoration, V55 and V56 preservation, managed block conflicts, changed files and export tests. |
| Startup | The old Node check accepted early runtimes without the required SQLite feature. Node versions are checked at the launcher. Copying and hashing use bounded batches of eight. The child handshake in the diagnostic probe has 15 seconds for cold startup. No production call or approval limit was relaxed. | Eight transport combinations and fresh local discovery. |
| Editor pairing | Previous setup only allowed one editor status route. Up to eight distinct local ports now retain their own reviewed fingerprints. A repeated registration preserves old pairings. | Two separate synthetic loopback servers served status requests. A definition change blocked the affected tool while the other remained usable. Eight entries exercised at the configuration layer. |
| PNG sharing | An operator can now choose a local screenshot for a client ticket. No paths enter the request. The client can collect only the released image. | Invalid inputs, changed review, cancellation, queue expiry, one-use collection, interrupted writer rollback and four competing readers. |
| Editor workflow | Unreal output can be checked in its original local directory. MetaHuman source mesh inspection now reports retained vertex percentages and unusual LOD counts. | Unreal API fixtures and receipt validation. Real Blender 4.3.2 render on Linux with simulated approvals. Unity and Unreal editor runs remain open. |
| Authentication | Both Python access profiles now parse only the OAuth scope grammar. Invalid issuer URLs and non-boolean readiness flags are refused. The Node OAuth client rejects a changed scope set when the provider returns one. | Local signatures, synthetic identity and introspection, PKCE callback fixtures, request revocation and mock token exchanges. |
| Credential handling | Windows DPAPI now has a distinct envelope for rotating OAuth bundles. A local, explicitly reviewed revocation command first disables the stored bundle, then requests revocation from the selected issuer. | Provider responses are simulated. Native DPAPI checks are in WINDOWS_TEST.cmd. No live grant was changed. |
| Regression completeness | Four Python modules were absent from the previous allowlist. A new test file now prevents a full-pass flag until it is reviewed and added. | The updated selection covers all 64 top-level test modules and tests the unlisted-file condition. |
| Distribution | The old ZIP verifier assumed a single flat manifest. It now verifies the release folder and both levels, including omitted or changed files. | Positive and negative archive fixtures plus final external digest and fresh extraction check. |

## Test results

| Check | Observed result |
|---|---|
| Python top-level suite | All 64 modules passed separately. 903 executions in the first complete run. After adding two cases, the updated five-module group passed 43/43, for 905 passing executions across the current modules. |
| Gateway | 475 selected. 472 initially passed, one native Windows test was skipped and two timed out under load. Both timed-out cases passed in a separate 35/35 rerun of the three selected files. The diagnostic startup deadline was increased. The HTTP progress test passed with its original timeout. There was no single all-green gateway run. |
| Desktop | 50/50 passed including pairing, changed fingerprint, PNG lifecycle, direct Unreal fixture import and launcher wiring. Eight local protocol and transport probes passed. |
| Client | The real Codex app-server in a temporary home listed all 10 tools. A separate MCP SDK client used the registered command to check health, ping, sample PNG, request and cancellation. The original test config was restored byte for byte. Zero paid model turns. |
| Setup controls | Quick cancellation and connection, repeat setup, 5 exported settings files, pause, resume, removal and retirement passed in a Linux terminal. |
| Blender | Blender 4.3.2 rendered a 12,312-vertex, 24,548-face OBJ. The isolated client obtained the [134,117-byte PNG](V60_BLENDER_TEST.png) only after simulated approval and could not collect it twice. |
| Stability | Two synthetic servers, 500 rounds, 1,000 successful calls and four explicit reconnects. After an interrupted writer, four clients competed to collect a released image. One received it and three repeats were refused. |
| Distribution | 7 offline wheel-handling tests passed. Four native Windows Job Object tests were skipped. The selected credential review scanned source text for common secret formats. It cannot guarantee that every secret would be found. |
| Dashboard | Endpoint and approval logic passed locally. A local Chromium launcher had no executable. The alternate browser could not reach the loopback test and blocked access to its error page. No visual or mobile viewport pass is claimed. |

Counts represent test executions. Several inherited test classes run familiar assertions in different profiles. Reruns do not increase the reported total. The 12 Windows launcher branches were simulated with GNU tools on Linux. The x64 EXE is unsigned. Its embedded checksums describe file contents and do not authenticate the publisher.

## Security and release limits

- Both read-only attempts to reach the existing Origen authentication check returned MCP error -32603. The remote service did not provide an underlying cause. This is independent of the local Codex test. The new build was never installed on that server.
- The offline [dependency inventory](Core/V60_DEPENDENCIES.json) covers active package metadata and a small advisory set on this build host. It recorded MCP 1.29.0 and PyJWT 2.13.0. They fall within published advisory ranges. The intended owner profile now refuses them. This does not establish exploitability of these particular code paths or the user's machine. FastMCP is absent here. Optional httpx2 is absent too. The Python 1.29 SDK served as an isolated test client only where a fixture explicitly allows it. No exposed provider used those packages.
- The current owner environment did not pass preflight. The reviewed host must supply matching packages, private state, trusted binary and configuration hashes, owner settings and independent audit key. Keep these out of shared logs. Live OAuth, MFA, revocation propagation, outage recovery, website and mobile account sessions still need real provider and host acceptance.
- Actual Windows ACLs, user-bound encryption, Job Objects, Windows Sandbox, publisher signing and logon behavior remain unverified. Do not disable Windows protections. The main connection uses a local client-managed process. It does not install a scheduled service.
- A machine-wide supply chain review, full advisory database scan, independent security assessment, long-duration soak and second-device testing remain open. No claim of zero bugs is made.
- The desktop profile exposes diagnostics and reviewed image workflows. Real Unity, Unreal and MetaHuman fitting, in-editor Undo, project changes, owner-only production tools and other host integrations are outside the verified desktop scope. Keep editor tests in disposable projects.
- No user's live configuration, account, editor, project, tunnel or existing installation was changed. Only private source copies and local test fixtures were used. The archived V59 input SHA-256 was `4f8b0363f1665810f8b4c349a82150ec2177508b7d81b72697907592f02c6b66`. Both input manifests matched.

## Reproduction

Work in a clean extracted folder. Keep test outputs outside Core. Commands below assume Core as the working directory, trusted local dependencies, and a disposable account. Some host tests are platform-specific.

- `node launch60.mjs check` verifies the package locally. The command uses a temporary install when no V60 copy exists.
- `python -B regression_acceptance.py --timeout 180` runs the complete reviewed selection in separate processes. Longer-running host fixtures may require isolated reruns on slow machines.
- `node --test --test-concurrency=1 checks*.test.mjs`, `node crash56.mjs`, `python -B codex60.py` and the Linux-only `python -B profile60.py .` cover desktop behavior.
- In origen-mcp, run `node --test --test-concurrency=1 tests/*.test.mjs` and `python -B -I tests/wheelhouse_test.py`. Linux process-limit fixtures require ORIGEN_PRLIMIT_SHA256 for a previously reviewed prlimit binary. The optional dashboard test is `python -B tests/browser-smoke.py`.
- Run `node acceptance60.mjs BLENDER_EXE REVIEWED_SHA256 NEW_PNG_PATH ABSOLUTE_OBJ_PATH` with trusted paths, the included evidence/V56/bollard.obj and a new output file. The harness simulates local approvals. For manual tests inspect the exact PNG before release.
