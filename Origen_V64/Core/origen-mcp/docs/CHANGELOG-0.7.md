# v0.7.0 — Pending-work implementation

- Offline dependency-tree review and staging: explicit SHA-256 manifest, exact package identities, scoped package support, flat dependency graph verification, missing/conflicting/unreferenced package rejection, native/embedded dependency rejection, digest-bound approval, and launch-time verification. No network or lifecycle scripts. This is not a general npm/Python resolver.
- Windows DPAPI CurrentUser provider for HTTP bearer credentials: explicit configuration, identity-bound entropy, fixed PowerShell program, stdin transport, bounded output and timeout, no passphrase fallback, and removal of the binding when cloned or renamed. Actual Windows execution test is platform-gated.
- One-time local host proof: isolated config, unique challenge, explicit tool, exclusive local receipt, check command and match verification. Does not attest host identity.
- Per-user Windows installer source and explicit Inno Setup compiler script. Build/installation not run here.
- Bundle directory case-collision protection and scoped package paths; corrected platform-specific isolation test assumption.
- CI workflow definitions for optional real browser testing and Windows installer build; not executed remotely.

See RELEASE_PLAN.md for remaining gates. No public publication, current-SDK conformance, or live ChatGPT/game engine connection is claimed.
