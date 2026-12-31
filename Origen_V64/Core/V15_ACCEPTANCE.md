# V15 — release acceptance and compatibility, not production approval

Base: exact extracted V14 ZIP. All 38 inherited Python files retained byte-for-byte. V1 archive backup is byte-identical to the original deliverable. The user's actual working installation is the authoritative baseline and was not accessed or modified. No new dependency, paid service, automatic startup, network exposure, package upgrade or change to existing runtime behavior.

## Fresh verification in this environment
- 186 general inherited tests, 9 adapter tests, 15 adversarial tests, 9 V14 native launcher tests: 219 passed in separate runs.
- 3 new wire fixture tests: actual subprocess stdin/stdout with bidirectional JSON-RPC fixture traffic (sampling, elicitation, resource update, progress, cancellation, extension and image byte hashes); actual loopback HTTP requests using guarded HTTP client (same-origin body preservation and redirect/cross-origin rejection). These are controlled fixtures, NOT official MCP SDK or ChatGPT conformance tests. Binary image payloads are synthetic, not decoded/rendered screenshots.
- 5 new host acceptance utility tests: content ordering, image data, structured output, error flags and strict JSON capture parsing.
- Total 227 distinct tests passed. Separate logs included.
- Actual MCP/FastMCP and pip-audit unavailable in this interpreter. Package index lookup returned no matching MCP distribution. No SDK installation or dependency upgrade attempted. No vulnerability audit result claimed.

## Run on Windows WITHOUT replacing your working gateway
1. Save any unsaved Blender scenes before testing modeling. Extract this package into a new directory, NOT D:\\OrigenMCP\\oauth-test. Keep original port, tunnel, dependencies and process unchanged.
2. From the new directory, use the exact Python interpreter that runs the existing gateway. For example, substitute that interpreter's absolute path below (do not install a new environment merely to run the readiness checker):

```powershell
& 'C:\path\to\existing\python.exe' .\host_acceptance.py host --root 'D:\OrigenMCP\oauth-test'
```

This command intentionally exits 2 because release approval remains manual. It reports only file presence, size, SHA-256, installed package versions, and remaining checks. It does not print file contents or credentials, start processes, or change files. If pip-audit is already installed, add `--audit-dependencies` for the optional real dependency scan (network required). Do not upgrade the working environment automatically.

3. Original OAuth gateway source review requires server.py, bridge_server.py, model_server.py, professional_server.py and relevant dependency lock/requirements files. Review them locally and remove embedded secrets, tokens, private identifiers and private service URLs before sharing. Do not send .env, OAuth client secrets, token caches, logs, databases, or the entire user profile. The readiness report is safe to inspect locally; share only after review.
4. For a separately configured local staging gateway, after confirming the selected endpoint belongs to that staging instance, optionally add `--probe-loopback http://127.0.0.1:8768/mcp`. The negative tests send anonymous and intentionally invalid credentials, and a nonexistent tool name only. Do not point at a third-party endpoint. This does not start a staging server; the host must configure it independently. Never put the native local STDIO trust mode on the network.
5. For a controlled deterministic test, capture native MCP tools/call result JSON from the original and candidate paths using the same input and upstream state. Store captures locally because they may contain private scene data. Compare them without printing payloads:

```powershell
& 'C:\path\to\existing\python.exe' .\host_acceptance.py compare .\baseline.json .\candidate.json
```

The comparison is exact except JSON object key ordering; it preserves content block order and compares full metadata, error flags, structured content, binary hashes. Differences may be legitimate for dynamic timestamps or live renders. Never treat a mismatch alone as a security defect, or an exact result alone as complete security evidence. The 128 MiB comparison budget is only for this offline diagnostic, not a new MCP communication limit.
6. Confirm real SDK transport compatibility (STDIO, Streamable HTTP, SSE), OAuth issuer/audience, signatures or introspection, expiry/revocation, state and PKCE enforcement, cross-user sessions, Windows least-privilege isolation, full capability negotiation, real ChatGPT screenshot/JSON parity, and controlled live conformance and penetration tests. Compare latency and scene state under identical workload. Test modeling only in a disposable scene with explicit approval, not the user's original model. Do not publish or replace V1 before these checks pass.

## Unresolved critical blockers
The original complete OAuth gateway and lockfiles are absent. Real Windows, live SDK, remote OAuth and actual ChatGPT capabilities cannot be proven in this environment. The new acceptance tooling is additive and does not close those blockers. No public production approval. No additional paid software/service fees; hardware, power, internet and any existing domain costs excluded.
