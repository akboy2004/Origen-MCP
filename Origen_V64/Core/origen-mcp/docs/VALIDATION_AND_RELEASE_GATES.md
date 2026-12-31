# V0.29 — shared schema validation and release evidence

This is an incremental hardening release, not full MCP conformance or a verified ChatGPT/Unity connection.

## Shared reviewed validation
The existing optional `schema-validator` profile is now used for sampled tool arguments and accepted callback forms as well as modern multi-round and Tasks input responses. The original objects are forwarded; validation does not rewrite, normalize, summarize, or execute them. The existing structural callback checks and approvals remain mandatory. When no reviewed Python validator is configured, the original bounded internal validator remains in force. The Python worker uses the reviewed installed `jsonschema` version, local references only, and a subprocess deadline. The general JSON Schema format vocabulary is annotation-only by default. This is not complete MCP-specific form-schema conformance or validation of every protocol envelope. Remote schemas remain blocked by design. See PARTIAL_CAPABILITY_UPGRADE.md for the profile setup.

## Uncertain task updates
After dispatching `tasks/update`, the pending input set is consumed even when the response is lost. A new explicit upstream `tasks/get` poll must confirm the outstanding input request before another update can be approved. No automatic replay.

## Verification
`npm run release:check` includes Python wheelhouse and Windows Job Object suites using the bundled JSON evidence runner. A skipped Windows suite is not success. An absent Python executable is reported as skipped; failures are not converted into passes. The native Windows tests require actual Windows. The release check cannot attest to ChatGPT thread availability, Unity behavior, full SDK conformance, or independent security review. The SDK probe still requires a locally reviewed official SDK installation. Do not install unknown packages to bypass these checks.

## Remaining release blockers
- Official MCP SDK package installation and independent conformance: registry lookup failed with EAI_AGAIN in the build environment. No SDK migration claimed.
- Full modern protocol and extensions, including remaining subscription and task/input modes: subsets only.
- Actual Windows Job Object execution, filesystem/network isolation, installer compile/install/uninstall: unavailable in this Linux environment. Job Objects are not a security sandbox.
- Actual ChatGPT normal Chat Mode and Unity/Blender integration: follow DESKTOP_BRIDGE_CHECK.md on the user's PC; synthetic receipts do not verify model visibility or the host UI.
- Real OAuth provider interoperability, independent security review, and sustained real workload testing: pending.

Use a disposable project and explicit local approvals until those gates pass. The release retains `productionReady: false`.
