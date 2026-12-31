# Origen MCP V61 · Private test build

The new local profile registers 18 desktop tools including 8 Studio tools. The six optional web connector calls require the separately configured owner service. Editor actions need local review. No user installation or live account was changed.

| Evidence | Outcome |
|---|---|
| Codex CLI app-server in a disposable home | 18 tools listed. SDK verified ping, preview, PNG and cancellation. Config restored exactly. |
| Desktop and Studio | 61 of 61 tests passed, including endpoint separation, approvals, cancellation, pairing, schema changes and simulated DOM controls. |
| Python | 65 modules passed separately. 916 test executions in the initial run. V61 module expanded from 11 to 13 and passed again, giving 918 across the current modules. |
| Node gateway | 475 selected, 467 passed initially, 7 failed and 1 native Windows test skipped. Intermediate rerun passed 53 of 57. Final serial rerun of all 57 cases across the four affected files passed with a local reviewed Linux prlimit pin. No single full green run. Timing under contention needs further work. |
| Blender 4.3.2 on Linux | Real test scene created nine objects, changed two and inspected one. The expected 1,500 mm width and 500 mm X offset matched. Duplicate-ID failure rolled back. Two geometric adjustment tests ran on synthetic meshes. |
| Security and packaging | 7 offline wheel checks passed. Windows launcher exercised 12 simulated branches. Both config and archive verification commands are included. |

## Limits

Native Windows ACL, DPAPI, Job Objects, Sandbox, publisher signing and end-user setup need acceptance. The optional EXE is unsigned. Use CONNECT.cmd. Do not bypass system warnings. Unity C# was not compiled here. Unreal and MetaHuman ran against test doubles. Actual editor visuals, interactive Undo, rig fidelity, long-running stability, browser rendering and phone operation remain unverified. The offline phone report contains counts only.

The optional owner preflight failed in this isolated environment. The existing remote service previously returned -32603. No live connection was requested for this build. Provider login, MFA, revocation propagation and remote runtime remain unverified. No independent security certification or public release approval is claimed. The older V60 evidence covers the prior build.

## Repeat locally

From Core run node --test --test-concurrency=1 checks*.test.mjs ui61.test.mjs and python -B -m unittest -v test_v61. From Core/origen-mcp run node --test --test-concurrency=1 tests/*.test.mjs using the appropriate reviewed host configuration. Use the remaining-work prompt for exact editor, Windows, privacy and release acceptance tasks.
