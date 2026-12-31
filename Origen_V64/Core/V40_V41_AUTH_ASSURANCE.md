# V40–V41 — Authentication assurance and managed admission

This consolidated staging candidate is derived from the exact V39 distribution. No changes to the existing Windows server, no new public listener, no provider account changes, no dependencies installed and no paid services activated.

## V40: provider-asserted MFA/passkey assurance

`auth_assurance.AssurancePolicy` is an opt-in policy for a reviewed provider that emits trustworthy `acr`, `auth_time`, `iat` and (if configured) `amr` on verified access tokens or the provider's authenticated access-token introspection response. The existing RSA JWT and opaque-token verifiers now accept `assurance_policy=`. They continue signature/token type/issuer/audience/active/expiry checks before applying this policy. ACR values are exact locally reviewed provider-specific mappings, not a claim that any generic `mfa` label implies phishing resistance. `required_amr` is optional and must have provider-specific semantics. No unverified ID token, client claim or unsigned JWT is accepted as proof. A successful result is limited by both token expiry and authentication freshness. Refreshing a token cannot refresh the authentication event. Existing verifier behavior remains unchanged when the policy is omitted.

For the strict JWT assurance profile an active-check callback is mandatory; for opaque tokens each verification uses the existing HTTPS introspection client without a cache. The operator must independently verify that the provider actually enforces MFA or passkey user verification and that its access-token claims or introspection assertions truthfully reflect the event. These modules are not a WebAuthn registration/assertion verifier or OAuth authorization server. Passkeys must be enrolled and verified by a compatible identity provider. An assurance claim does not prevent theft of an otherwise valid bearer token. Sender-constrained tokens remain unsupported and rejected. No step-up HTTP challenge or PKCE client flow is added here. The current GitHub/FastMCP provider's ability to support these claims is unverified. A provider without these claims fails closed under the strict profile; do not invent claims or silently downgrade.

## V41: assured managed gateway admission

`assured_gateway.AssuredManagedSecurity` combines V40 with the audited enrollment, request limits, revocation and emergency pause. It requires a reviewed provider verifier with assurance and uses `bind_token()` to create an in-process credential binding. Other arbitrary verifier closures (including a plain provider closure) are rejected on all authorization checkpoints using this instance. Use the same instance for every exposed route, UnifiedHost, legacy session binding and all extensions. No raw credentials are returned to clients or logged by this module. Binding is a trusted host operation, not a tool. This protects against accidental integration fallback, not malicious Python in the same process or unreviewed alternate HTTP paths. No real HTTP/SDK listener is added.

Trusted local composition outline (not an executable deployment config):
```
policy = AssurancePolicy(issuer=reviewed_issuer, audience=reviewed_audience,
    accepted_acr=frozenset(reviewed_provider_acr_values),
    max_age_seconds=reviewed_freshness_window,
    required_amr=frozenset(reviewed_provider_amr_values),
    provider_mapping_reviewed=True)
# Construct JWTAccessVerifier or IntrospectionVerifier with assurance_policy=policy,
# real provider credentials and real active verification as required.
# Construct AssuredManagedSecurity(..., provider_verifier=verifier,
#    registry=protected_registry, journal=protected_journal).
# Supply that exact security instance to IntegratedGateway and UnifiedHost.
# Host maps an authenticated request to security.bind_token(actual_bearer).
# Do not resume or publish until independent actual host release gates pass.
```
An authentication freshness window is an operator choice: overly short windows can interrupt authorized long operations or result retrieval; no automatic replay. The existing audited security starts paused. Local administration still needs protected OS access and independently verified deployment gates; no real administrator passkey login is implemented. No hidden device control is added.

## Evidence
V40_TESTS.txt: 15 new tests + 52 inherited tests, all passed (67 total). V41_TESTS.txt: 9 new tests + 66 inherited tests, all passed (75 total). The two groups comprise 142 test executions, 24 new and 118 inherited. JWT tests use generated RSA keys; introspection uses mock HTTPS responses; the unified host tests use a local synthetic upstream. No real IdP/MCP SDK, public or Windows claim. Two existing Python verifier modules changed to wire the optional assurance policy. All other V39 Python sources unchanged. Original V1 rollback ZIP retained byte-for-byte. Full historic suite not rerun.

## References
- RFC 9068 §2.2.1 https://www.rfc-editor.org/rfc/rfc9068.html
- RFC 9470 https://www.rfc-editor.org/rfc/rfc9470.html
- OWASP Passkey Security https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html

## Open release gates
Original OAuth source, actual provider-supported MFA/passkey enrollment/login, PKCE/state/redirect lifecycle, authentic provider token claims and revocation, real SDK v1/v2 wiring, native Apps rendering, remote task/subscription callbacks, Windows editor containment, actual device enrollment, tunnel operation, dependency CVE audit and real security/performance testing. Do not replace the working server or expose this candidate publicly. No release approval.
