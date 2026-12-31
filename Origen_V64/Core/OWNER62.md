# V64 private owner connector

For ChatGPT and the general MCP Hub use the dedicated profile. Follow the pinned owner environment, identity and private deployment checks below. Run `python -B owner_sdk62.py --chatgpt` for the isolated 12-tool test, then use `python -B chat_https64.py` in this Core folder for the owner service at 127.0.0.1 port 8767 behind the reviewed private HTTPS proxy. On the same PC, run CHATGPT.cmd, use Direct · Owner HTTPS + OAuth and connect. Use the private authenticated /mcp endpoint. Check origen_ping and origen_find_tools. Keep all other routes private. See [ChatGPT](../CHATGPT.md). The six calls and gateway_v61 instructions below describe the older, separate profile.

Local Codex and Studio work independently of this optional profile. Keep the dashboard, session links and editor socket on the operator PC. The six owner calls provide capabilities, scene requests, character requests, ticket status, cancellation and one-time collection. They cannot pair tools, approve work or release results. The older preview profile has its own opt-in.

## What the offline checks established

The prior live service returned JSON-RPC `-32603`, a generic internal error. No live service logs or running deployment were examined. These are reproducible local faults and possible causes. They do not identify the failure of that deployment.

| Local observation | V62 change |
|---|---|
| The V61 dependency check required MCP 1.x while FastMCP Slim 4.2.9 requires MCP 2.x. | A separate owner environment uses FastMCP 4.2.9 and MCP 2.4.1. Keep SDK 1.x auxiliary test environments separate. |
| A real Node diagnostic with SDK 2 failed on the old `inputSchema` attribute. | Owner routes read SDK 2 snake-case fields, retain SDK 1 aliases and handle pagination. |
| FastMCP serializes the root issuer with a trailing slash. | The discovery check expects that exact issuer and a separate `/mcp` audience. The configured HTTPS origin still has no trailing slash. |
| After a token swap the GitHub verifier returns the GitHub user ID as client and no expiry. Legacy authorization could reject even an enrolled client. | The resource middleware first verifies the provider and token mapping. It uses the verified proxy access JWT for the downstream client, issuer, audience, expiry and exact `read:user` scope. GitHub supplies the login, numeric subject and verified scope. Unverified claims never establish enrollment. |
| A queued Studio request could remain available after the local enrollment ended. | A job expires at the earliest of 30 minutes, token expiry and enrollment expiry. The local revoke command attempts scoped cleanup. In-flight edits become uncertain. |

Login, PKCE exchanges with ChatGPT, provider MFA, provider-wide revocation, actual internet transport and any existing OAuth grants remain unverified. The GitHub profile exposes no trusted fresh MFA assertion. `origen_auth_check` returns `mfa_verified: null`. An account-level two-factor setting alone cannot establish recent MFA for this session.

## Reproduce without signing in

Run from Core in an isolated test account. Use a clean Python 3.12 virtual environment for the pinned owner stack. Use the platform-specific hash lock for that interpreter and OS. Example for Linux x64 with reviewed wheels already available locally, replacing WHEELS with their directory. On Windows x64 use `owner62-win312.txt` and separately verify the environment on that host.

```text
python -m pip install --no-index --find-links WHEELS --require-hashes --only-binary=:all: -r owner62-wheels.txt
python -m pip check
python -B -m unittest -v test_owner62
python -B owner_sdk62.py
```

The SDK check starts a real FastMCP application in-process. It uses a temporary home and local Node fingerprint, initializes an empty Node gateway, simulates GitHub and the upstream refresh response, and seeds a synthetic authorization code after the external handshake. It opens no public socket. The fixture registers 17 base tools, four preview tools and six Studio tools. It tests anonymous rejection, issuer, audience, advertised S256, verified identity binding, outage recovery, three Node diagnostics, all six Studio calls, a synthetic local review, collection replay denial and session revocation. No scene is edited. FastMCP rejects an immediate duplicate refresh while retaining the successor grant during its 60-second grace period. The test advances the provider clock past that period and checks that reuse ends the grant. Provider-side revocation is mocked. A real provider may issue no refresh token.

## Owner-run web and mobile checklist

1. Back up your existing private state, provider storage and independent audit checkpoint offline. Keep the audit key separate. Do not initialize over existing state, reuse someone else's binary hashes, enable public forwarding or run multiple writers. Reconcile revocations before restoring any backup.
2. First run the offline tests above and `REMOTE_CHECK.cmd` with **O**. Resolve actual failed checks locally. The correct entry point is `python -B gateway_v61.py` from V64 Core. It uses existing reviewed owner settings and the local listener on 127.0.0.1 port 8767. Only opt in with `ORIGEN_STUDIO_V61=reviewed` after installing the V64 desktop queue. The older `ORIGEN_STUDIO` flag controls previews separately. Use **L** only against your own reviewed listener. Require anonymous denial and matching discovery.
3. On your already authorized private connector, check the exact origin, redirect and requested scope. Use ChatGPT web to sign in yourself. Verify the provider account, any MFA prompt and the exact registered OAuth client ID locally. Preserve existing approvals. For an unrecognized client, stop until independently verified. Repeat on mobile. A shared client ID gives a shared revocation boundary.
4. Test `origen_auth_check`, `origen_ping`, then `origen_studio_capabilities`. Confirm V64 and the correct profile. Use a disposable request, cancel it and check status. Test an independently authorized second client and verify that its different client ID cannot collect the first client's ticket. Keep every ticket private.
5. Disconnect the disposable client, check its provider grants, then test local revocation only for a separately designated test enrollment. Never revoke a production enrollment as a test. Check the audit checkpoint, verify denial after restart, and inspect the local queue before resuming. A client disconnect alone does not revoke all grants.

## Revocation and recovery

The existing local `bridge_access.py revoke --client REVIEWED_TEST_ID` operation is terminal for that registration. It commits the registry denial before calling the pinned helper. It cancels pending, approved, review and released V64 Studio work scoped to that client. It marks running work uncertain and clears the claim. A short fence blocks already authorized inserts during the 30-second helper window. Another client and desktop requests remain separate. The hashed job index is deleted with the ticket. Expired short fences are removed on subsequent owner queue activity.

If the helper is absent or unverified, the CLI returns exit code 2 with `studio.verified=false` after the registry denial. Pause Studio locally and inspect all remote work. A provider-side revoke, an older CLI, a direct database change, or a process crash cannot guarantee queue cleanup. The operator can still pause locally. Automatic withdrawal on an interrupted submission is best effort. A result lost after collection cannot be retrieved again. Inspect the actual editor before deciding whether a new request is safe.

For another `-32603`, record the failing stage, tool name, UTC time and error code only. Compare discovery, authenticated access, local Node diagnostics and Studio separately. Keep raw SDK logs, database contents, redirect URLs, private identities, session links, client IDs, tokens and exception traces private. Do not retry an edit on an ambiguous reply.
