# V10: authentication policy and session binding (staging)

V9 is the base. All 27 existing Python files are preserved byte-for-byte (see integrity verification). V10 adds `gateway_security.py` and `test_gateway_security.py`. No listener, account changes, public deployment or SDK install occurred. No additional paid dependency.

## Actual implementation

- `VerifiedAccess`: typed, normalized facts obtained ONLY from the host's trusted access-token verifier. Exact issuer, intended audience, immutable subject/client identity, expiry and credential binding checks. No raw JWT decoding or self-asserted claims accepted from MCP arguments. No inbound bearer forwarded upstream.
- `GatewaySecurity`: local immutable grants for each identity/server/action/key; optional scope requirements. Explicit `all_keys=True` is possible for trusted tools and resources. Bounded active request contexts, cooperative verifier timeout, request expiry, cleanup on cancellation and fail-closed behavior. Re-verification before every authorization checkpoint. Scope increases require a new request context; reductions take effect on the next check. A local emergency disable invalidates outstanding contexts even after re-enabling the identity.
- `LegacySessionBindings`: optional bounded, expiring mapping between host-issued legacy session IDs and authenticated issuer/subject/client plus revocation generation. A refreshed credential of the same identity can open a new authenticated request and use its existing legacy session. Other identities cannot use or close it. Stateless MCP does not require this mapping.
- Router accepts `security.authorize` directly. The native MCP result is not altered. Existing V9 default behavior and source are not replaced.

## Host integration contract (illustrative, not deployed)

```python
from gateway_security import GatewaySecurity, Grant
from capability_router import CapabilityRouter

# All values below are trusted host configuration, not model/tool parameters.
# `issuer`, `audience`, `owner_subject`, `owner_client`, `routes`, and
# `capability_grants` must come from reviewed local configuration.
owner = (issuer, owner_subject, owner_client)
grants = (
    Grant('blender', 'discover'),
    Grant('blender', 'connect'),
    Grant('blender', 'capabilities'),
    Grant('blender', 'call', all_keys=True,
          required_scopes=frozenset({'approved-tools'})),
)
security = GatewaySecurity(issuer, audience, {owner: grants})
router = CapabilityRouter(routes, security.authorize, grants=capability_grants)

# `verify_current_request` must be a trusted async host closure that returns
# VerifiedAccess after actual SDK/provider validation; never expose it as an MCP tool.
# The provider must issue the configured scope, or change the local mapping to its
# actual supported scopes. Do not blindly enable all tools on untrusted servers.
async def call_from_authenticated_host(verify_current_request, server, name, args):
    async with security.request(verify_current_request) as handle:
        return await router.call_tool(handle, server, name, args)
```

`all_keys=True` is an explicit grant for a reviewed route, not an automatic grant to every server. It does not override the independent ServerRoute allowlist or CapabilityGrants. For resources/prompts add the corresponding discovery and per-item grants. Existing modelling functionality is not changed. Use separate trusted credentials for upstream services.

## Important trust boundaries and operational cost

The verifier MUST independently validate the token signature (or authenticated introspection for opaque tokens), token type, active status, not-before, expiration, audience and issuer. Do not derive VerifiedAccess from a caller-controlled dictionary or an unverified token decode. Credential IDs must be stable and non-secret (e.g. trusted verifier-provided identifier or a host-keyed token fingerprint). This module does not implement OAuth flows, PKCE enforcement, token issuance, cryptographic verification or provider revocation. Local disabling does not undo actions already executed. The callback is trusted code; an async verifier must avoid blocking the event loop. If it returns cached facts, the revocation detection delay depends on that cache and provider. Repeated online introspection can add latency, especially during discovery; use the provider's reviewed validation strategy and benchmark against real workloads. No claim of zero latency. The local request registry is single-process/single-loop and does not substitute for shared storage in a clustered deployment. Legacy IDs must be generated securely by the host and bound before use. The module is not installed as HTTP middleware; the host must apply per-request authentication to all relevant methods including deletion and event delivery. It does not prevent theft/replay of a valid bearer token by the same identity.

## Process isolation: critical staging gate, not implemented here

See `WINDOWS_ISOLATION.md`. Arbitrary-code modeling can execute with the Blender host's privileges; a route policy cannot sandbox Python. Existing tool remains unchanged. Do not publicly expose arbitrary execution before verifying a separate restricted execution environment and per-tool approval. No Windows sandbox claim.

## Verification

25 new offline tests: verified-facts policy, wrong issuer/audience/client, expiry, provider rejection, credential swap, scope escalation/reduction, local revoke, lifecycle, cross-context handles, legacy binding and native output parity. `TEST_RESULTS.txt`: actual combined 154-test suite run in Python 3.13.5; no real OAuth/SDK/Windows process integration. Existing mocks remain mocks. Production release gate remains open.
