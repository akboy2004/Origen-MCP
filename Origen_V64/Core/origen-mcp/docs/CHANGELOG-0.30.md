# 0.30.0 — Windows Sandbox PC-test preview

- Added opt-in disposable Windows Sandbox PowerShell jobs with fixed mappings and disabled networking/redirected devices, protected client, and bounded memory configuration.
- Added exact script/source snapshot staging, pre-launch verification and local owner confirmed post-closure output collection; no auto-import, no host-shell fallback.
- Added isolated gateway policy and explicit mixed trusted-engine policy, both blocking built-in host command recipes.
- Added MCP staging/result tools, local CLI and separate Windows smoke-test helper. Updated installer source and version consistency.
- Native Windows Sandbox and Job Object execution, live ChatGPT/Unity and full OS sandbox for host processes remain unverified. This is a PC-test preview, not a production-ready security release.
