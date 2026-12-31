# Origen Personal Server V46 — managed integration and real SDK acceptance

Status: local staging candidate, **not production-approved**. Base verified against V45 SHA-256
`a26d3d3200155b8a2f5080af6c35d189fcec7b3540bd92af873459af4cde0c88`.
Original V1 rollback SHA-256 remains
`fe3a257dfaefa97e76d18ab4d986063a1915f186fc7b7353a6fd1d03560e480d`.
No live configuration, paid service, credentials, provider enrollment, public routes, OS settings,
or working server changed. No dependency installed or downgraded.

## Integration defects fixed

- **Strict managed App route:** V45 wrapped the authenticated verifier in an ordinary closure,
  conflicting with the strict provider-only credential requirement. V46 admits the original
  credential via the shared security instance and makes an operation pin. The strict path
  issues only its own exact credential type; identity, credential, scopes, local generation,
  gateway epoch, deadline and current validity are rechecked. A previously pinned credential
  cannot be extended by pinning again. Discovery, read, consent and re-read retain the same
  reviewed content digest. No App bytes execute. A final provider/operation check occurs before
  returning the native reviewed resource.
- **Recovered task polling and mutation:** owner HMAC comparison now occurs on the actual
  admitted request before connecting; no arbitrary closure is passed to strict admission.
  Refreshed access by the same still-authorized identity works; another approved identity is
  denied before connecting. Existing encrypted task records, route/epoch review, per-tool
  grants and mutation write-ahead journal remain. No automatic retries or mutation replay.
- **Local HTTP request continuity:** the admitted operation's epoch/generation and provider
  identity are pinned into the subsequent routed request, rather than checking epoch only
  before output. A pause/resume invalidates old admitted work at its next check. This is
  not rollback of an operation already admitted to an upstream.
- **SDK error grouping:** pure authorization-denial exception groups from SDK/AnyIO cleanup
  are treated as authorization denial without leaking detail; mixed exception groups remain
  generic uncertain upstream failures, never automatically retried.

## Real installed SDK acceptance

Python 3.12.16; official installed Python `mcp==1.29.0`. The existing production
`sdk_transports._sdk_version` acceptance floor (stable 1.30+ v1) and separate v2 gate
are intentionally unchanged. Exact 1.29.0 acceptance probes are **test-only**.

- Existing `host_sdk_smoke.py`: actual SDK client + local subprocess STDIO fixture, all ten
  documented checks passed (protocol, capabilities, discovery, ordered native text/two images,
  structured JSON, error flag, resource and prompt).
- New `test_v46_integration.py`: actual SDK ClientSession over real loopback TCP/HTTP,
  synthetic signed token and ephemeral server, negotiated initialization, tool/resource/prompt
  methods, live POST SSE progress received before the upstream is released, preserved ordered
  native payload, metadata and structured data, session DELETE cleanup.
- Actual SDK ClientSession + local subprocess STDIO reverse callback fixture, integrated
  through StrictManaged -> UnifiedHost -> SecureInteractions -> InteractiveGateway ->
  CallbackBridge. Sampling and pinned form elicitation actually crossed the SDK wire and
  returned typed responses. Consent rejection prevented the handler from running; local revoke
  during consent prevented callbacks and result disclosure. The synthetic sampling result
  is deliberately a stub; no LLM API, personal data, real IdP, actual host UI or real user
  consent is involved. The reviewed production connector was not enabled with the older SDK.

The legacy test client wrapper in the installed SDK emits a deprecation warning but passes;
this is not a statement of production support for that version. The 2025-11-25 transport
profile only was exercised; official transport specification:
https://modelcontextprotocol.io/specification/2025-11-25/basic/transports .
Standalone GET SSE streams remain unsupported, and local HTTP must not be tunneled.

## Remaining completion and release requirements

| Capability | V46 evidence | Still required before claiming full implementation |
|---|---|---|
| Strict managed App resource consent | Integrated local test; deny on pause/revoke | Actual host UI consent, negotiated capability, iframe sandbox/CSP and client tool-call gating |
| Durable task ownership/recovery | Signed synthetic provider, same-owner refresh, foreign denial, mutation deduplication | Actual reviewed SDK v2/remote task server and real provider |
| Remote reverse callbacks | Real SDK upstream STDIO wire + strict consent policy | Actual remote downstream authenticated conversation, genuine user approval, correlation and lifecycle tests |
| Native MCP SDK | Real installed SDK 1.29.0 STDIO and HTTP acceptance | Target gateway's pinned supported SDK/FastMCP, actual upstream tools, actual ChatGPT connector, v2 compatibility |
| MFA/passkey | Existing provider assurance and signed synthetic claims | Real reviewed IdP enrollment and MFA/passkey/PKCE login lifecycle, provider revocation and mapping |
| Central management | Local registry, durable audit, consent, revocation integration | Actual live enrolled identities, admin host integration, protected keys/ACLs; never remote PC control |
| Windows isolation | Prior configs and Linux evidence | Separate actual Windows worker/VM and NTFS ACL/device/network/process lifecycle evidence |
| Automatic provider failover | Prior recovery/monitor fixture and fail-closed recommendation | Real provisioned endpoints, fresh audience-specific authorization and tested client reconnect, no blind retry |
| Production audit | Full unit-test discovery in this workspace | Actual pinned host dependencies, current vulnerability audit, independent authorized security test, live workload and soak tests |

Actual current Origen OAuth Gateway V2 tool call returned
`Mcp error: -32603: Internal error`. The live gateway did not return an authenticated
response. Do not treat local test credentials or historical proofs as current live authorization.

To close the remaining real integration gates, obtain the original gateway's sanitized
`server.py`, `bridge_server.py`, `model_server.py`, actual dependency files/lock,
provider type and reviewed local host setup. Do **not** include .env, raw tokens, passwords,
client secrets, private keys or credential stores. Reconnect the Origen OAuth Gateway V2
connector. Test side-by-side on an authorized Windows fixture before considering deployment.

New public callback handlers, cross-provider automatic activation or arbitrary remote
execution can expand the attack surface. Do not activate them without reviewing the actual
host, identity and permission boundaries and obtaining specific user authorization.
No release gate was waived; old evidence remains historical.

## Final test and package evidence

- 14 new integration tests passed (including the real SDK STDIO callbacks and HTTP test).
- Full `python -m unittest discover -v`: **750 test executions passed**, zero failures/errors,
  no reported skips. This includes inherited and imported fixture classes, so 750 is not a
  claim of unique checks. Do not add the 14 targeted executions to the full run count.
- All ten standalone SDK smoke checks passed. `python -m pip check` found no broken
  installed dependency requirements in this Linux workspace, **not** a vulnerability scan.
- Actual SDK version is older than the production connector gate; FastMCP, WebAuthn and
  pip-audit are not installed in this workspace.
- Read `V46_TARGETED_TESTS.txt`, `V46_REGRESSION.txt`, `V46_SDK_STDIO.json`, and
  `V46_TEST_ENVIRONMENT.json` for reproduction/evidence.
