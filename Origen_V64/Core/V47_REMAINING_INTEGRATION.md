# V47 — local fresh-session failover and Windows acceptance

Staging only. Based on the exact V46 Library archive SHA256 e01f96b0b54c8f1708d3956ae260edf96c78a513da11c524a5f162b109fdefc0. No existing production code or dependencies changed. Original V1 backup SHA256 fe3a257dfaefa97e76d18ab4d986063a1915f186fc7b7353a6fd1d03560e480d.

## Fresh-session failover
`failover_session.FreshSessionFailover` connects the existing reviewed connectivity monitor to the existing SDK HttpConnector. Local opt-in only. On a new session request, choose a reviewed healthy endpoint, obtain a fresh token through the host's trusted async login callback, verify the provider's assurance, active status, exact single resource audience and explicitly mapped identity, recheck the monitor/gates and initialize exactly one session. Recheck authorization after SDK initialization. Previous credential identifiers are rejected within the lifetime of the coordinator (bounded history; not persistent). No stored raw credential history or automatic operation replay. An uncertain execution is returned to the caller. The caller is trusted and must not retain the raw session or use it outside the context. Live revocation during tool execution must be enforced by the actual remote server; this module is not an additional per-tool security boundary. Does not implement an IdP login, automatically move an existing ChatGPT connector, launch a tunnel, switch DNS, or transparently migrate a session. No provider connection or real SDK session was used in the new tests: they use real signed RSA tokens with synthetic claims, synthetic health responses, and a fixture connector. No change to the existing SDK acceptance gate.

## Windows fixture
`windows_acceptance.py` stages the fixed `windows_guest_fixture.py` using the existing Windows Sandbox staging code. A dedicated portable Windows Python runtime with a reviewed hash is required. The resulting `.wsb` requests disabled networking, read-only input/runtime, and other existing isolation settings. Verify, then manually launch only on an authorized Windows Sandbox host. Guest checks read and write-open on the two mapped fixture files, and scratch writes inside the guest; missing files are not counted as denied access. Guest report is observational, not cryptographic attestation. No real editor, network isolation, resource containment or Windows VM execution was verified. No OS settings changed.

Example PowerShell from extracted V47 directory (replace placeholders with real absolute paths; stage directory must not exist):

```powershell
python .\windows_acceptance.py inspect-runtime "D:\OrigenFixture\PortablePython"
python .\windows_acceptance.py stage --runtime "D:\OrigenFixture\PortablePython" --destination "D:\OrigenFixture\SandboxV47" --runtime-sha256 "<reviewed hash from previous step>" --confirm "STAGE SYNTHETIC WINDOWS FIXTURE"
python .\windows_acceptance.py verify "D:\OrigenFixture\SandboxV47"
```

Only after reviewing the staged files, manually open `isolated_job.wsb` on the actual host. Do not map real projects or credentials. Windows Sandbox availability depends on edition/hardware; no feature installation is performed. See Microsoft Windows Sandbox configuration docs: https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file .

## Evidence and blockers
- 12 new failover tests, 6 new Windows staging/fixture tests, 113 selected regression executions passed. Full discovery attempted but timed out; no full V47 pass claimed. V46's 750 historical executions are not fresh evidence.
- Current environment Linux Python 3.13.5, MCP SDK/FastMCP/pip-audit missing; no dependency installation or version downgrade. Official SDK tests from V46 remain historical.
- Browser sandbox launch failed under the current root runtime; a non-root blank-page attempt timed out. No untrusted App content executed; no sandbox bypass. Real MCP Apps host rendering/bridge remains incomplete. Spec: https://modelcontextprotocol.io/extensions/apps/overview .
- Live OAuth connector retry: tool failed internally. No current live authorization evidence. Actual provider enrollment/passkey/PKCE login, real approved endpoints and client reconnect, Windows editor/process/network containment, actual MCP Apps rendering and live SDK compatibility remain open. Real host source and configuration needed; never provide secrets, tokens, .env, private keys or credential stores.
- No public release approved. No new listener, public endpoint, purchase, production configuration or live gateway change. Do not replace original working server.
