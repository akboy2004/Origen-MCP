# V16 — side-by-side host integration preparation

Base: exact V15 archive. All inherited Python files unchanged. The V1 archive remains included byte-for-byte. The original Windows installation is still the authority. This is preparation tooling, not a new production gateway.

## What was added
`host_staging.py` copies the actual local baseline's four known source modules and any existing named adapter helpers into a fresh baseline directory, and places the same core files with the candidate adapter and its six helpers in a separate candidate directory. It checks SHA-256 after each copy, compares top-level `@mcp.tool` function names and AST signatures (including defaults and type annotations) in the two inspection adapters, and refuses to stage on missing tools or changed signatures. It never imports or executes gateway code, launches services, changes ports, installs packages, or writes to the working directory. No `.env`, token cache, logs, databases or private keys are deliberately copied. Source files can contain embedded credentials, so both staging copies and reports are for local use only. Windows ACLs, concurrent local modification and arbitrary import dependencies are not validated; use a private local directory and stop editing the source during staging. Static signature matching is not proof of behavior or dynamically registered tool parity.

## Run on the actual PC (PowerShell)
Extract V16 into a separate directory, and open PowerShell there. Use the existing gateway Python interpreter, or another Python 3.11+ for staging only. Do not change the existing server or tunnel.

```powershell
$python = 'C:\path\to\existing\python.exe'
& $python .\host_staging.py --root 'D:\OrigenMCP\oauth-test' --destination 'D:\OrigenMCP\v16-staging'
```

Replace the interpreter placeholder with the actual interpreter. The staging destination must not exist. `STAGING_REPORT.json` will contain hashes and static contract differences, not file contents. If any core source is missing or differs in signature, stop and review the actual source; do not bypass the check. A partially created staging folder is never automatically deleted. The utility does not create a complete virtual environment, copy other imports or configure a new OAuth client. Both copies can still use port 8767, the existing Blender endpoint, and original OAuth configuration. DO NOT launch either while the working gateway is running without first reviewing and independently configuring a separate staging endpoint, OAuth issuer/resource URLs, and test scene. Never expose native local STDIO on a public endpoint.

For host readiness (does not launch anything):

```powershell
& $python .\host_acceptance.py host --root 'D:\OrigenMCP\oauth-test'
```

If pip-audit is already installed in the actual environment, add `--audit-dependencies` to run the optional online vulnerability audit. Do not automatically upgrade dependencies or upload source/credentials. See V15_ACCEPTANCE.md for exact native result parity and negative loopback staging probes.

## Evidence and pending release gates
Eight fresh V16 staging tests passed using temporary fixtures and the actual archived V1 adapter. All four V1 tool signatures match the candidate by static AST comparison. V15's 227 tests are historical and not re-run in V16. Original Windows source files, installed MCP SDK, FastMCP, pip-audit and a configured staging OAuth endpoint are not available here. Actual cryptographic OAuth verification, revocation, Windows least privilege, dependency CVE audit, real SDK transport conformance, native ChatGPT output and latency comparison remain pending. No production approval and no change to the working server. No new paid dependency or service.
