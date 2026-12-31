# Origen MCP V64 operator guide

For MCP servers, ChatGPT and local agents use [the V64 guide](CHATGPT.md). The outer CONNECT.cmd registers the local desktop service in your Codex settings. The following profiles are separate. They never start when a desktop client calls a tool.

## Desktop and editor checks

Use OPTIONS.cmd to add trusted local MCP status routes. The app connects only to explicitly entered loopback ports on the /mcp path. It negotiates metadata twice, allows one recognised, pinned read-only diagnostic per port and provides an empty input schema. The first route starts with editor__ and subsequent ones start with editor2__ through editor8__. This is a status workflow. A server can mislabel an action as read-only, so only pair a server you trust. The diagnostic result can contain project information. No API token is forwarded during this pairing. A raw Blender add-on socket or a protected HTTP route needs its own adapter.

The desktop profile supports 26 tools before any pairing. Two Hub operations provide tool search and reviewed calls. [Project handoff](PROJECTS.md) adds five local project tools. [Studio](STUDIO_GUIDE.md) adds 8 tools for native jobs, reviewed editor calls and ticket handling. The four base diagnostics are origen_ping, origen_version, origen_status and origen_preview_sample. The four preview operations are origen_preview_request, origen_preview_status, origen_preview_cancel and origen_preview_collect. Two further desktop tools are origen_image_request and origen_connection_health. The gateway's own version remains 0.34.0. The desktop revision appears in connection health.

Use the original [capture instructions](Core/V56_CHECKPOINT.md#unity-and-unreal) for isolated editor work. The compatible Unreal helper still uses a Saved/OrigenPreview.json plan and an OrigenV56 output directory. You can now paste that directory directly in REVIEW.cmd. The operator checks the folder name, approved job, plan, dimensions and PNG receipt before a review copy is created. The fallback of copying both files into the job folder remains supported. This confirms file consistency, not the identity of a renderer. Release remains manual. The MetaHuman helper reports LOD retention and notes missing materials, equal counts or increasing complexity. It cannot establish a good facial fit. Keep disposable levels separate from your master project.

## Older six-operation owner profile

Local desktop registration is independent of the web connector. No tunnel, account registration or public listener is created. The Studio approval dashboard stays on the PC. A reviewed web client can request native jobs and collect explicitly released results when the private owner service runs on that same account and computer.

1. Install the V64 desktop profile first to initialize the private queue. Run the existing owner preflight in REMOTE_CHECK.cmd using your previously reviewed environment. Keep your existing credentials, separate audit key, user approval list and origin checks in place.
2. For the V64 owner profile, use the matching extracted **Core/gateway_v61.py** entry point with the pinned Node executable, V64 hash-locked owner environment and reviewed owner settings. The new entry point requires a passing preflight. In the private owner service environment set **ORIGEN_STUDIO_V61=reviewed** only when you want these six additional RPCs. The older ORIGEN_STUDIO flag independently enables the legacy preview workflow.
3. Run **python -B gateway_v61.py** from the extracted Core folder in that environment instead of starting the older entry point on the same port. The optional bridge continues to use the prior local listener. It does not start the desktop dashboard. Restarting an older process without the V64 entry point will not enable these actions.
4. The new owner calls are origen_studio_capabilities, origen_scene_request, origen_metahuman_request, origen_studio_status, origen_studio_cancel and origen_studio_collect. A client cannot approve, run paired editor commands, change pairing or release data over these calls. Owner tickets are bound to the authenticated subject and OAuth client. Each call rechecks owner authorization. Requests expire with their initial access token or enrollment, or after 30 minutes, whichever is earliest.
5. Review incoming **REMOTE** plans on the operator PC. If you revoke a client, pause pending jobs locally as well. A locally claimed edit may still finish. Live provider MFA, revocation propagation, sign-in and phone rendering require separate acceptance. Do not expose the Studio dashboard or the editor link over the internet.

## Existing private owner bridge

Use REMOTE_CHECK.cmd for preflight on the owner PC. The offline option does not contact a service. The local option contacts only the configured owner listener on 127.0.0.1 port 8767 for anonymous access and metadata checks. Never paste an access token, private key or client secret into a prompt. The owner app checks its SDK and dependency versions before loading FastMCP. Use a reviewed Python environment and the [V64 owner checklist](Core/OWNER62.md) for existing endpoints. An offline pass establishes prerequisites only. It leaves provider login, MFA, revocation and public release unverified.

The desktop profile uses built-in Node modules. Use the [owner setup and diagnostic checklist](Core/OWNER62.md) for a separate CPython 3.12 environment. The new profile uses FastMCP 4.2.9 with MCP 2.4.1. Use the matching Linux or Windows x64 hash lock and check all transitive packages. Review the Pillow advisory in [the audit](V62_AUDIT.md) before any deployment. Earlier dependency reports describe older environments.

## Advanced downstream OAuth

These controls are for an existing reviewed HTTP server configured in the Node gateway. They cannot sign a user into ChatGPT or change the GitHub owner's login. They have no client-callable admin tool. Stop other gateway instances and disable the selected upstream before changing credentials. Keep the vault outside the source and inside a private folder. Never put tokens into arguments. Use a separate vault file for each server. Keep previous vaults private and manage any earlier grants separately.

- For Windows, the existing vault-bind command now accepts CurrentUser DPAPI for rotating OAuth bundles as well as single bearer tokens. A DPAPI bundle is stored as version 4. It cannot be opened through the passphrase provider or reused under a different ID or resource. Do not enable this on a production account until WINDOWS_TEST.cmd passes on the intended machine. Actual native testing is pending.
- For acquisition use the reviewed OAuth profile with oauth-acquire, --store-refresh and --reviewed. Use oauth-auto-refresh only for a reviewed provider with explicit expiry and refresh rotation. An ambiguous refresh consumes the old refresh credential locally. Sign in again instead of replaying the old token. The manual refresh path can retain the previous unexpired access token. Treat it as active until expiry or revocation.
- For deliberate revocation of a stored rotating bundle create a private JSON object with exactly two fields. The profile must be the original approved OAuth profile object. The revocationEndpoint must be the provider's own verified RFC 7009 HTTPS endpoint on that issuer's origin. Do not guess the endpoint. No secrets belong in this file.
- The local operator command from Core is `node origen-mcp/src/cli.mjs oauth-revoke SERVER_ID REVIEW.json --reviewed --config CONFIG.json`. This changes credentials. It expires the local bundle first and submits one request per stored token with redirects disabled. A lost reply or incomplete acknowledgement leaves the local vault disabled. Check grants in the provider account before re-enrolling. HTTP 200 alone does not prove invalidation across every session. The command does not terminate other processes or invalidate credentials already held in memory elsewhere. Local desktop disconnect and OAuth revocation are separate operations.

## References

- [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- [OAuth scopes, RFC 6749 section 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [Token revocation, RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)
- [Node.js 24.24.0 release](https://nodejs.org/en/blog/release/v24.24.0/)
- [Python MCP SDK advisory](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-fmmv-w9g8-j3gc)
- [PyJWT advisory](https://github.com/jpadilla/pyjwt/security/advisories/GHSA-r6x4-923q-g947)
- [Starlette advisory](https://github.com/advisories/GHSA-jp82-jpqv-5vv3)
