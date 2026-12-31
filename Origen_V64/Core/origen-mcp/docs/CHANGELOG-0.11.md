# V0.11.0 — Offline dependency installation and SDK readiness

- Added reviewed npm lockfile v2/v3 snapshot inspection and staging, with nested package paths and two versions of a dependency in one tree.
- Supports exact stable versions, caret and tilde ranges; checks nearest-package resolution, package identities, lock dependencies, registry SHA-512 integrity and user-reviewed SHA-256 hashes. Rejects unsupported ranges, aliases, peers, optional packages, overrides and native/bundled dependencies.
- Validates the exact archive inventory and review digest; existing bundle integrity and disabled-server staging remain in effect. No npm scripts, network or package entrypoints are executed during staging.
- Added a separate Python wheelhouse tool for reviewed pure Python wheels, with archive and RECORD validation, bounded paths, collision detection, external URL and startup-hook rejection, hash-pinned offline pip installation into a new directory, and failure cleanup.
- Added optional SDK v2 stdio legacy-mode interoperability smoke probe, with skipped evidence when SDK is absent. This is not a migration or modern-protocol implementation.
- Added 7 Node regression tests and 7 separate Python tests, including real nested Node MCP handshake and real offline pip installation of synthetic dependent packages. Added cross-platform Python CI job (not run remotely).
