# V12 — Local configuration and management foundation

## Included
- `mcp_manager.py`: preview a common `mcpServers` JSON file without launching processes or contacting servers. Supports STDIO, Streamable HTTP (`http` alias), and legacy SSE. No automatic installation or discovery of unreviewed executables.
- Explicit local policy selects server IDs, specific tools or all tools, resources, resource templates, prompts, optional pooling, timeouts and workload limits. Missing grants deny by default. Full tool access is an explicit trusted-owner choice; it includes mutating and arbitrary-code tools if the upstream offers them. The actual host authorization policy must independently permit each operation.
- Local approval receipt binds the exact source file bytes (SHA-256) to the selected policy. Changes require reapproval. Previous approval receipt is saved atomically and can be restored only with the matching original configuration. The manager does not back up or copy raw config or secrets. Use a single local operator for state changes; protect state/config with OS ACLs. Receipts are not signatures and cannot protect against a compromised local account.
- Remote header values must use `${env:NAME}` or `Bearer ${env:NAME}`. STDIO environment references are resolved at route construction; literal STDIO values are allowed for compatibility but should never contain secrets. Do not put secrets in URLs, args, config or policy. Existing environment values are not copied into receipts or dashboard. OS environment variables are not an encrypted credential vault.
- Local diagnostics: `probe` explicitly initializes one approved route and requests its first tool-list page, without invoking any tool. Starting a reviewed STDIO server can itself have side effects. Reports only counts, not raw data. It is not a complete connectivity/security audit.
- Offline HTML snapshot dashboard: server IDs, transport, local approval and pooling configuration; no web listener, remote controls, scripts, credentials, URLs or external assets. Approval status is not a live health measurement.
- Existing V11 Python files untouched. No automatic activation in original gateway. V12 is a library and local CLI, not a replacement OAuth server.

## Usage (Windows PowerShell)
Copy the example files to your own local staging folder, edit the placeholder paths and IDs, remove unused example endpoints, and review exact commands/args and policy locally. No commands below install packages. Set environment references locally in a protected session; do not paste credentials into chat or commit them.

```powershell
python .\mcp_manager.py --config .\mcp_config.json --state .\private-state preview
# Copy the reviewed SHA256 from preview; review your policy file as well.
python .\mcp_manager.py --config .\mcp_config.json --state .\private-state approve --policy .\mcp_policy.json --sha256 REVIEWED_DIGEST
python .\mcp_manager.py --config .\mcp_config.json --state .\private-state status
python .\mcp_manager.py --config .\mcp_config.json --state .\private-state dashboard | Set-Content -Encoding utf8 .\local-dashboard.html
# Only after reviewing the executable/endpoint and verifying the local SDK:
python .\mcp_manager.py --config .\mcp_config.json --state .\private-state probe local-example
```
For rollback, restore the prior exact configuration from your own private backup, then use `rollback` in place of `status`. Rollback affects the receipt only; it does not stop existing server processes, revoke running sessions, or restore software. Reconstruct routes and retire old sessions in the trusted host after any policy/config change.

`build_routes` returns routes, capability grants and pool policies for the existing V9/V11 classes. The host must supply a real authorization callback and trusted credential/session partition function. Do not expose these management functions as remote MCP tools. Explicit path approval is required for STDIO; relative executable names must be resolved and reviewed locally first. Unsupported import fields are reported as errors, not silently ignored. Legacy SDK compatibility and real target-host integration remain unverified.

## Verification
19 new tests; 196 distinct tests passed across targeted/partial combined and remaining-module runs. The combined run was interrupted by an environment timeout; its partial log is retained. The remaining 73-test group completed successfully. These are offline and mock/loopback tests, not a real SDK or OAuth deployment audit.

## Open release blockers
Actual OAuth verifier and token revocation, provider/session integration, Windows OS isolation, SDK compatibility, end-to-end native output, public tunnel testing, MCP Apps/sampling/elicitation/MRTR and durable tasks. Live CPU/RAM/network monitoring, remote or GUI lifecycle controls, automatic Windows startup and encrypted credential storage are not implemented in this iteration. Existing foreground launcher remains unchanged. Additional software or service fees: zero; existing hardware, internet, electricity and domain costs excluded.
