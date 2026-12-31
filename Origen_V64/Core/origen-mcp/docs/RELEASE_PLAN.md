# Release gates — v0.19.0

| Area | Current evidence | Remaining gate |
|---|---|---|
| Local connectivity | 8 protocol/transport probes, isolated host-kit and actual local one-time receipt | Normal ChatGPT Desktop Chat Mode on entitled account, Codex and other real clients |
| Gateway | Existing multi-server, schema pins, permissions, progress and cancellation | Official latest SDK, current protocol conformance, older SSE server support |
| Installation | Dependency-free packages and flat exact-version offline dependency tree | General npm/Python dependency resolution, native dependencies, registry installs |
| Credentials | Existing passphrase vault tested; Windows DPAPI implementation and platform-gated test | Windows execution and ACL review, macOS Keychain/Linux Secret Service |
| Isolation | Opt-in Linux Bubblewrap profile, fail-closed behavior | Actual containment (optional isolation-check script supplied), Windows/macOS sandbox and process-tree controls |
| Integrations | Reviewed configuration profiles and synthetic MCP fixtures | Real Blender, Unity, Playwright, filesystem, Unreal/Godot on authorized disposable projects |
| Dashboard | API automated tests | Browser smoke blocked here; browser CI not yet run |
| QA | Local Linux regression, 1,000-call synthetic stability check and protocol matrix | Windows/macOS CI, independent audit, 24-hour soak, real tool selection benchmarks |
| Distribution | Source ZIP, plugin ZIP and offline npm package; Windows installer source | Compile/test Windows EXE, signing, public GitHub/npm release |

Registry DNS resolution unavailable. Browser policy blocks loopback navigation. Bubblewrap and Windows runtime/compiler are not installed in this environment. Do not bypass these controls. No connected GitHub repository matching `origen-mcp` was found and the available connector does not expose repository creation/public release operations. The npm package remains private until actual release gates are satisfied. No claim of production readiness.

V0.9: bounded composition schema support, single-server compatibility diagnostics, and a local release-check evidence runner are now implemented. Local verification does not clear any external host gates. See `HOST_VERIFICATION.md` for the required human/host steps. The official SDK registry lookup still returns DNS EAI_AGAIN in the development environment.

V0.10: release evidence classification and downstream protocol boundaries hardened. A skipped or partial result no longer counts as a full local pass. Registry DNS retry still failed. Remaining external gates above are unchanged.

V0.11: restricted offline lockfile staging supports nested npm dependencies and simple stable ranges; separate wheelhouse utility performs hash-pinned offline Python installs. General online resolution, broader package compatibility, real third-party MCP execution and official SDK migration remain open. The optional SDK smoke probe is skipped when no SDK is installed; registry lookup again failed with EAI_AGAIN. See `DEPENDENCY_INSTALLATION.md`.

V0.12: locally opted-in Unity project filesystem tools with one-time edit approval and recovery are implemented. Synthetic MCP communication and local file tests are not proof of actual engine or ChatGPT support. Personal workflow should prioritize isolated host proof, disposable Unity/Blender project tests, then visual feedback and controlled build/diagnostic execution. Full shell automation, OS sandboxing and production distribution remain open.

V0.13: fixed, locally registered command recipes with per-call approval, bounded process output and execution feedback tested on Linux. General sandboxed terminal, Windows descendant isolation, real engine build and ChatGPT host verification remain open. Next personal-agent milestone: project source-content indexing, bounded task state and real Unity/Blender feedback on a disposable workspace, after the host connection gate.

V0.14: semantic transparent passthrough for approved tool results and JSON-RPC errors with bounded progress text, supported metadata and local review. Host-specific visibility of output remains unverified. Project indexing, task continuation, real Unity/Blender coordination and visual feedback still need implementation or host verification.

V0.15–0.16: live project source search, notes/checkpoints, original PNG reads and engine preflight implemented with synthetic tests. V0.17: opt-in upstream execution metadata receipts and conservative interruption recovery. Actual game engine and ChatGPT host gates are still open. Next priority: real visual feedback and local host verification rather than synthetic feature expansion.

V0.18 adds bounded visual capture handoff. V0.19 adds an isolated synthetic downstream bridge proof and fixes stale Windows installer version metadata. Actual Windows, normal Chat Mode and engine gates remain open; see DESKTOP_BRIDGE_CHECK.md.

V0.25: combined opt-in modern core protocol, legacy stdio host callbacks, task/form adapters, byte-exact artifact chunks and reviewed OAuth token acquisition. Not full conformance. Native modern extensions, full schema validator, OAuth lifecycle, actual SDK, Windows process isolation, actual host and engine verification remain release gates. See ADVANCED_COMPATIBILITY.md.

V0.27 extends partial capabilities with a reviewed optional Python schema backend, native modern Tasks and form continuation, automatic guarded OAuth rotation, and local resource admission/POSIX cleanup. See PARTIAL_CAPABILITY_UPGRADE.md. Full SDK/spec, Windows isolation, actual host/engines and production readiness remain open.
