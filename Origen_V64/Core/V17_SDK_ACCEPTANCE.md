# V17 — host SDK acceptance probe

V16 remains the base; every inherited Python source file is unchanged. The original V1 ZIP remains embedded unchanged. This release adds diagnostics only; it does not install, upgrade, start, expose or replace the working gateway. No paid software or service is required.

## Run on the real Windows host
Extract V17 to a new private folder. Open PowerShell in that folder. Use the exact interpreter/environment that runs your original working MCP gateway; `python` below is correct only if that environment is activated. No need to stop Blender or the original gateway for these read-only checks.

```powershell
python .\host_sdk_smoke.py
python .\host_acceptance.py host --root 'D:\OrigenMCP\oauth-test'
```

The first command launches only a bundled synthetic STDIO peer; it does not connect to a real application. It attempts ten checks using the installed MCP v1 SDK: protocol negotiation, capabilities, discovery, ordered native text/images, structured JSON, error flag, resources and prompts. No installation, credentials, remote URL or external network is required. For an SDK family not reviewed, it reports that status instead of changing dependencies. A missing SDK, mismatch or probe failure exits 2. The second command inventories named source files and installed dependencies without printing code or secrets and intentionally exits 2 while release gates remain open. Review the output before sharing it. See V16_HOST_INTEGRATION.md for independent staging, and V15_ACCEPTANCE.md for result comparison and optional host dependency audit. Never replace V1 just because the diagnostic passes.

## Verified in this environment
7 new tests passed, including an actual fixture subprocess, mismatch detection, missing/unsupported SDK handling and simulated SDK session checks. 8 V16 staging tests were rerun successfully: 15 fresh tests total. The installed SDK is absent here, so the real SDK probe correctly returned sdk_not_installed; no actual SDK integration pass is claimed. Earlier 227 V15 tests are historical, not rerun here. The current Windows source, real OAuth verifier and lockfiles remain unavailable. No public release approval. Full remote SDK compatibility, authentication, isolation, real dependency CVE audit and V1/candidate live parity remain open. The fixture uses a valid synthetic 1x1 PNG, not a Blender render. The source and metadata checks do not certify security.
