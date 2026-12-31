# V0.25.0 — Combined compatibility preview

- Opt-in legacy stdio sampling and form elicitation callbacks with two local approvals, cancellation and bounded requests.
- Project-scoped byte-preserving artifact reads with per-chunk and whole-file integrity checks.
- Opt-in modern 2026 HTTP upstream and modern downstream core stdio/HTTP subset, mandatory result discriminators, strict routing, no silent downgrade/replay.
- Modern upstream Tasks adapter with in-memory handles, approved input/cancel and exact structured response; form-only multi-round continuation with single-use handles.
- Reviewed OAuth public-client acquisition with PKCE and encrypted token vault, without automatic discovery or refresh.
- Reject successful-looking JSON-RPC result on an HTTP 400 error response.
- 26 focused regression tests. See ADVANCED_COMPATIBILITY.md for limitations and release gates.
