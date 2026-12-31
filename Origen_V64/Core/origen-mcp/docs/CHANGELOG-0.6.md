# V0.6.0 — readiness, migration and release diagnostics

60 individual implementation changes across six capability groups. These are not 60 independent integrations. Tests cover representative normal and negative paths; host-specific verification remains outstanding.

## A. Non-executing readiness diagnostics (10)
1. Node runtime minimum check.
2. Desktop platform classification.
3. Configuration-file presence and regular-file check.
4. Owner-only configuration permission warning on POSIX.
5. Hard-link count warning.
6. Empty inventory warning.
7. Per-server executable and working-directory checks.
8. Staged source integrity warnings and blocking failures.
9. Credential availability and isolation dependency checks.
10. Policy/fingerprint review and enabled-server readiness aggregation.

## B. Reviewed bulk configuration import (10)
11. Multi-server import preview without modifying the destination.
12. Support for the `mcpServers` and `servers` JSON layouts.
13. Inventory and destination-capacity limits.
14. Optional server ID prefix.
15. Selected subset API with duplicate selection rejection.
16. Collision and invalid identifier detection.
17. Ambiguous transport and unknown field rejection.
18. Existing credential-bearing entries skipped without revealing their values.
19. Review digest binds source, options and destination snapshot.
20. Atomic import of accepted entries, all disabled with empty permissions.

## C. Persistent audit history (10)
21. Saved audit-session listing with bounded inventory.
22. Session name validation and unrelated-file exclusion.
23. Regular-file and size checks before reading.
24. JSONL parsing with malformed-line accounting.
25. Strict metadata-only schema, reject additional fields.
26. Exact server and status filters.
27. Optional date-range filters with validation.
28. Bounded pagination and has-more indicator.
29. Aggregation by server, status and top tools.
30. Explicit not-tamper-proof status in audit report.

## D. Offline dependency metadata review (10)
31. Local package identity/version validation.
32. Inventory of runtime, optional, peer and development dependencies.
33. Exact-version versus range/tag classification.
34. Non-registry and alias specification detection.
35. Lifecycle-script presence detection without script content disclosure.
36. npm lockfile v2/v3 structure and package identity validation.
37. Locked package count and bounded metadata reading.
38. Integrity metadata presence checks (not artifact verification).
39. Non-default registry, linked source and transitive install-script flags.
40. Missing direct lockfile dependency reporting and explicit no-install result.

## E. Actual loopback HTTP probe (10)
41. Isolated ephemeral gateway using empty configuration.
42. Random per-probe authentication token.
43. Unauthenticated request rejection check.
44. Real HTTP initialization handshake and version validation.
45. Pre-initialization tools/list rejection check.
46. Initialized-notification acknowledgement check.
47. Built-in discovery check.
48. Ping/version/status tool execution and result validation.
49. Session deletion and post-termination rejection check.
50. Bounded request timeouts and deterministic cleanup.

## F. Client and local management (10)
51. Configuration SHA-256 fingerprint command.
52. Host support/readiness matrix explicitly marked unverified.
53. Exclusive client snippet export (JSON or TOML), no overwrite.
54. Extension validation and export digest/byte count.
55. Config loading reuses bounded non-symlink file reader.
56. Authenticated readiness dashboard endpoint and panel.
57. Client compatibility dashboard panel.
58. Authenticated audit-session listing and selector.
59. Authenticated audit-report view with pagination API.
60. Release version consistency in probe regression tests.

## Verification and boundaries
- 98 previous tests plus 30 new automated tests, 128 passed in Linux/Node 22.
- No external server installed or launched for metadata review; the HTTP probe uses a local empty gateway.
- Dependency plan is metadata inspection only; it does not install dependencies, resolve dependency graphs, validate downloaded integrity, or scan vulnerabilities.
- Bulk import is deliberately quarantined; review original source before applying. The digest is a change-detection mechanism, not a signature or security certification.
- Dashboard APIs tested; browser visual testing remains outstanding. No actual ChatGPT Desktop, Unity, Blender, Windows or macOS test in this environment.
