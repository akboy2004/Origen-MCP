# V36 — secure interactive MCP staging

## Implementation
`secure_interactions.py` adds an opt-in `SecureInteractions` trusted-host wrapper around the existing `UnifiedHost`, retaining the reviewed route, authentication, per-tool authorization and request-scoped callback connector. Existing ordinary tools and native responses are not modified. No listener, public route, external link opening, browser renderer, or new dependency is added.

- Each server/tool pair has an explicit local `InteractionPolicy`. Only callbacks negotiated by the host and locally allowed are offered to the upstream connection. Sampling is opt-in, with per-request callback count and requested output-token budgets. The restricted profile disallows cross-server context and sampling tools/tool choice. Host sampling implementation must enforce context minimization, actual output budgets, consent and usage limits itself; this wrapper cannot control client-side model behavior or billing.
- Form elicitation uses exact locally reviewed request digests, including message and schema. Only bounded enumerated string choices and scalar numeric/boolean fields are accepted; additional fields, free text and URL mode are rejected in this profile. Validate accepted responses against the reviewed schema and reject unexpected response metadata. Do not approve forms requesting secrets, even if they fit the schema. Trusted UI must show provenance, actual requested content and safe consent controls. No prompt-injection classifier or universal prevention is claimed.
- Consent binds to an exact request snapshot. Changed data, exhausted budgets, unnegotiated features, denial and revocation are rejected, not silently transformed. No automatic retry. Root listing is not enabled by this profile; existing legacy pathways remain separate and must never be publicly exposed as a bypass.
- Apps: exact locally reviewed digest of the native resource result (HTML and metadata), one `ui://` HTML resource, no requested network/device permissions or unsupported UI metadata in this profile. After consent, re-read through the existing authenticated route, pin issuer/subject/client/credential across reads, reject changed content and return native result. This is a resource preflight, not a sandbox or renderer. It does not prove that HTML is benign or prevent networking on its own. Actual host must enforce sandboxed iframe, restrictive CSP and Permissions-Policy, validated message source/session, no unapproved navigation/links, per-tool authorization and consent. Never render raw HTML in privileged host origin. No remote Apps tool-call proxy is added.

## Local trusted host example
```python
from secure_interactions import SecureInteractions, InteractionPolicy, review_digest
# reviewed_form and reviewed_app_result are locally inspected, pinned data,
# not untrusted remote tool arguments. Do not automatically approve new digests.
secure = SecureInteractions(unified_host,
    policies={('reviewed-server','reviewed-tool'): InteractionPolicy(
        sampling=True, form_pins=frozenset({review_digest(reviewed_form)}))},
    app_pins={('reviewed-server','reviewed-tool'): review_digest(reviewed_app_result)})
# Host supplies the actual negotiated capability set, async verifier, real consent
# handler and genuine client handlers. See test_secure_interactions.py for fixtures.
```

The interactive review payload cap is 2 MiB serialized JSON, only in this opt-in profile. Ordinary native MCP result budgets and behavior remain unchanged. Oversize reviewed payloads are explicitly refused, never truncated. Local operator must configure budgets suitable for actual workflows. Existing generic host APIs are not changed or exposed; public binding must enforce the secure path without any bypass.

## Verification
19 new integration fixture tests and 146 targeted inherited test executions passed. Tests exercise the existing in-process UnifiedHost and InteractiveGateway, exact native results, changed form and app data, missing capability, consent refusal, sample budgets, external context and tools, response schema enforcement, revocation, credential/identity continuity and repeat App reads. No real MCP SDK is installed in the test environment. No real client sampling, browser rendering, Windows sandbox, remote OAuth or public endpoint test occurred. Full historical suite not rerun. No production release approval.

## References
- https://modelcontextprotocol.io/extensions/apps/overview
- https://apps.extensions.modelcontextprotocol.io/api/documents/csp-and-cors.html
- https://ts.sdk.modelcontextprotocol.io/v2/servers/elicitation
