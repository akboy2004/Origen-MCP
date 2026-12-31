# V0.5.0 — Implementation inventory

Four major capability groups. The following 40 entries are individual implemented changes/controls, not 40 separately certified modules.

## Encrypted local HTTP credentials (14)
1. Local encrypted token envelope, versioned format.
2. AES-256-GCM authenticated encryption.
3. scrypt-derived key with random salt.
4. Random per-encryption nonce.
5. Exact URL and server-ID binding through authenticated data.
6. Bounded printable bearer-token validation.
7. Master-passphrase length validation.
8. `vault-bind` local CLI with disabled-server requirement and approval reset.
9. `vault-put` stdin input, no token argument.
10. Exclusive initial file creation with owner-only mode on POSIX.
11. Explicit atomic rotation after validating existing credential.
12. `vault-check` non-disclosing decryption probe.
13. `vault-unbind` with file retention; clone/rename clears the binding.
14. Actual HTTP bearer integration; prevents master/downstream token from being forwarded as an upstream environment credential.

## Offline npm archive installation (14)
15. Local `npm-inspect` command.
16. SHA-256 verification before parsing.
17. Bounded compressed archive read.
18. Bounded decompression.
19. Strict ustar checksum and termination validation.
20. Package-root-only extraction.
21. Portable safe file and directory names.
22. File count and total size ceilings.
23. Reject links, special entries and extended metadata headers.
24. Reject case-colliding paths and file/directory collisions.
25. Validate package name and exact version.
26. Require explicit existing `.mjs` entrypoint.
27. Refuse dependency categories and embedded node_modules; never execute lifecycle scripts.
28. `npm-stage` converts verified contents into a pinned, disabled MCP bundle.

## Optional Linux isolation (7)
29. `isolation` CLI, only on disabled servers and with approval reset.
30. Only staged artifacts/bundles qualify; no arbitrary executable wrapper.
31. Platform and fixed Bubblewrap executable checks; refuse unavailable isolation.
32. Restrict system-installed runtime and staged root; reject symlinked root.
33. Request isolated namespaces, dropped capabilities and process-parent lifecycle flags.
34. Clear environment and use temporary home with read-only mounts.
35. Diagnostics for unavailable isolation; no ordinary-launch fallback. Actual containment not tested.

## Installed-release integrity (5)
36. `verify-install` CLI with nonzero exit for discrepancies.
37. Local or independently supplied reference manifest selection.
38. Validate reference paths, file hashes and case collisions.
39. Bounded recursive inventory with symlink and unexpected-path rejection.
40. Report missing, modified and additional files individually.

Limitations: general dependency installers, OS-native keychain, Windows sandbox and installer, official SDK, actual Bubblewrap runtime, browser UI, real game engines, ChatGPT Plus normal chat and GitHub release remain incomplete. The CLI additions do not add new dashboard panels. No network package installation or third-party code execution occurred during archive inspection. Synthetic MCP fixture processes were used in tests.
