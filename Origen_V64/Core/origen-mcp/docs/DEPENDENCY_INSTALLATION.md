# Reviewed dependency installation

## npm lockfile snapshot (restricted offline mode)

Start from a trusted, reviewed production-only npm lockfile v2 or v3 and exact package tarballs from its publisher/registry. Do not run arbitrary package code to prepare this snapshot. The tool does not fetch or generate a lockfile. Put the lockfile, tarballs and manifest in the same local directory. Use one archive record for each `packages` key including the root (`""`); each archive must be an npm tarball with the expected name/version. Example manifest (replace all placeholder hashes with the reviewed actual SHA-256 values):

```json
{
  "version": 1,
  "lock": "package-lock.json",
  "lockSha256": "<64 lowercase hexadecimal characters>",
  "entry": "server.mjs",
  "archives": {
    "": {"file": "root.tgz", "sha256": "<64 lowercase hexadecimal characters>"},
    "node_modules/example": {"file": "example.tgz", "sha256": "<64 lowercase hexadecimal characters>"}
  }
}
```

Use `node src/cli.mjs lock-inspect PATH_TO_MANIFEST`. Review package source and metadata, lockfile provenance and hashes independently; then run `node src/cli.mjs lock-stage SERVER_ID PATH_TO_MANIFEST REVIEW_DIGEST --reviewed`. The staged server remains disabled and its tools are unapproved. Enable only after reviewing the exact executable and source. The existing gateway verifies the bundle before process launch. A checksum is not proof of trust or safety. Staged code is not sandboxed unless a supported, explicitly configured OS isolation provider is enabled.

Supported: stable numeric `x.y.z`, `^x.y.z`, `~x.y.z`, nested production dependencies and trusted registry tarballs with SHA-512 integrity. Limits: 32 packages, 256 files, 64 MiB expanded, 16 MiB per archive, portable path restrictions. No general npm resolver, registry downloads, prereleases, arbitrary range syntax, peer/optional/dev/bundled/native dependencies, aliases, git sources, lifecycle scripts, or automatic entrypoint discovery. Root entry must be explicit `.mjs`. Large packages, hidden filenames and unusual tar formats can be rejected. Use the existing reviewed manual configuration for trusted packages outside this scope.

## Python offline wheelhouse

Run with a trusted Python interpreter that already has pip. Create a reviewed manifest containing exact versions and SHA-256 wheel hashes. Example (placeholder hashes):

```json
{"version":1,"wheels":[{"name":"example","version":"1.0.0","file":"example-1.0.0-py3-none-any.whl","sha256":"<64 lowercase hexadecimal characters>"}]}
```

Place all wheels, including dependencies, beside the manifest. Inspect with `python -I scripts/wheelhouse.py inspect PATH_TO_MANIFEST`. Review code and provenance. Then use `python -I scripts/wheelhouse.py install PATH_TO_MANIFEST NEW_OUTPUT_DIRECTORY REVIEW_DIGEST --reviewed`. It requires a new directory; pip runs with no index, hash requirements, binary-only and disabled bytecode generation, using copied verified wheels. It checks dependency compatibility via pip. No installed module is imported by this workflow. This is a separate staging utility, not automatic MCP registration or a sandbox. Do not add the output directory to the Python path or launch its code before reviewing it and selecting an appropriate isolated execution environment.

Supported: pure `py3-none-any` wheels with numeric versions, SHA-256 RECORD entries, simple dependency constraints, all dependencies supplied locally. Rejects native wheels, scripts/entry point metadata, startup hooks, direct URLs, extras, markers, source distributions, path collisions and unlisted files. No online fetching or automatic interpreter installation. Pip flags reduce unintended network use; they are not OS-level network isolation. Real third-party wheel compatibility remains unverified.

## SDK migration gate

Official SDK v2 splits client and server packages and introduces `server/discover` plus modern transport semantics. Keep the existing legacy runtime until the new adapter passes independent conformance and real host tests. In a disposable copy on a trusted machine, review and install the pinned official `@modelcontextprotocol/client` v2 package and its lockfile with lifecycle scripts disabled. Then run `npm run test:sdk`. The optional probe checks legacy stdio handshake, tool discovery and ping using the SDK; it uses an isolated empty gateway config, not user servers. If the SDK is absent it reports skipped. Passing this probe would not demonstrate 2026 protocol support.

## Research references

- Official SDK repository: https://github.com/modelcontextprotocol/typescript-sdk
- SDK upgrade: https://ts.sdk.modelcontextprotocol.io/v2/migration/upgrade-to-v2
- Protocol migration: https://ts.sdk.modelcontextprotocol.io/v2/migration/support-2026-07-28
- SDK connection API: https://ts.sdk.modelcontextprotocol.io/v2/clients/connect
- npm clean installs: https://docs.npmjs.com/cli/commands/npm-ci/
- pip secure installs: https://pip.pypa.io/en/stable/topics/secure-installs/
- pip offline downloads: https://pip.pypa.io/en/stable/cli/pip_download/
- Wheel format: https://packaging.python.org/en/latest/specifications/binary-distribution-format/
