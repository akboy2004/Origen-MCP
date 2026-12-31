# V6: authorization recheck and OAuth discovery verification

Base: `Origen_Personal_Server_Free_Hardened_v5.zip`. This is an incremental adapter patch, not a complete OAuth implementation. No paid services, no changes to original host or live Blender.

## Confirmed adapter finding
The v5 adapter checked owner authorization before acquiring the lock, after acquiring it, and before returning a tool result. However, schema discovery and validation occur between the second check and actual tool execution. V6 adds another owner check immediately before `session.call_tool`. A mock regression simulates owner denial after schema validation and verifies the upstream tool never executes. This only reuses the base `require_owner`; it cannot establish whether that function revalidates token expiry or revocation.

## New local verification utility
`oauth_metadata_check.py` reads only the two fixed well-known URLs on literal `127.0.0.1`. It does not fetch advertised URLs, follow redirects, use a proxy, transmit tokens, or send mutation requests. The response size is bounded; duplicate JSON keys and nonfinite constants are rejected. Checks exact expected public resource and issuer, issuer membership, HTTPS endpoints and advertised PKCE S256. Supply expected values from trusted configuration, not from received metadata. HTTPS endpoint syntax is not verification of endpoint ownership. This utility is intended for the existing root-mounted OAuth issuer; different deployment paths need review. It does not test actual PKCE enforcement, redirect binding, token validation, session binding, or revocation. No positive public-release approval is possible.

## Host commands (existing environment; staging only)

```powershell
python -m unittest discover -v
python .\personal_host.py doctor
python .\release_check.py --root . --audit-dependencies
python .\security_probe.py
# Substitute independently verified public URLs; do not paste credentials.
python .\oauth_metadata_check.py --resource 'https://YOUR-HOST/mcp' --issuer 'https://YOUR-ISSUER'
```

The release checker intentionally exits nonzero even when individual checks succeed. A running local gateway is required for HTTP probes. Do not publish a new tunnel to test. Preserve the original source and backups. No client needs to send a valid token to these diagnostic tools.

## Release blockers
`server.py`, `bridge_server.py`, `model_server.py`, actual lockfiles and Windows deployment are not available in this environment. Need actual token verifier, stable issuer, authorized controlled identities for positive/negative tests, session binding, revocation and isolation of existing Python execution tool. Native output forwarding remains unchanged from v5; actual SDK/client round-trip and progress forwarding remain unverified. No new global middleware or authentication provider has been substituted for the existing gateway. Test results are offline unit/mock/loopback/synthetic, not a production penetration test.
