# V0.31 — Managed Windows Sandbox, validation and modern progress

This is an upgrade for the existing private Origen MCP source/desktop plugin. It is not a V1 release or proof of a ChatGPT account entitlement. No real Unity project or Windows PC has been modified.

## 1. Start with the harmless Windows smoke test

Use Node.js 22+, a supported Windows edition and hardware virtualization. Windows Sandbox is an optional Windows feature. Read `WINDOWS_SANDBOX_TEST.md` for manual setup. The new **managed** flow requires Windows 11 24H2 or later and the newer Store Windows Sandbox CLI. The real `wsb.exe` must be accessible to the current local user; an execution alias, reparse point, or changed binary is rejected. Do not modify WindowsApps permissions, disable security policy, or elevate the Gateway to work around an error.

Check the Windows Sandbox package and CLI locally:

```powershell
Get-AppxPackage -Name WindowsSandbox | Select-Object Name, Version, InstallLocation
wsb --version
wsb list
```

The commands below use a **canonical, reviewed** absolute path to the genuine Microsoft executable, not a WindowsApps execution alias. Check its package origin and signature locally. If the executable is unavailable or blocked, use the manual smoke test instead; do not download a random binary named wsb.exe.

```powershell
$wsb = 'C:\path\to\reviewed\wsb.exe' # replace with actual canonical path
Get-AuthenticodeSignature -LiteralPath $wsb | Format-List Status,SignerCertificate
$sha = (Get-FileHash -LiteralPath $wsb -Algorithm SHA256).Hash.ToLowerInvariant()
.\scripts\windows-sandbox-check.ps1 -Phase Managed -WsbExe $wsb -WsbSha256 $sha
```

The managed test prepares a disposable project, not the real game. It creates an exclusive launch-intent receipt with a unique Windows Sandbox GUID, refuses an unrelated running VM, revalidates the `.wsb` and read-only inputs, starts the exact VM using inline XML, requests its interactive connection, and waits up to three minutes after connection for the published guest result file. Start, connect and stop each have separate bounded deadlines. It then requests shutdown of that exact ID and checks the reported instance list. No shell payload executes on the host. No automatic fallback to host execution is possible. The guest runner publishes `result.json` only after writing stdout/stderr, with an atomic same-directory rename from `result.pending`.

The managed command has not been run against the native Windows CLI here; its orchestration was verified using simulated controllers. The actual CLI JSON layout, app policy, execution alias handling, logon behavior, stop semantics and VM availability need a native smoke test. Unknown list layouts or states fail closed; they are not guessed. A successful list check is not proof of hypervisor shutdown or effective isolation. Confirm disposal yourself, then use the collection command printed by the test. The reported guest status and output are untrusted. No files are automatically imported into the project.

If the managed phase fails, preserve the config and job directory printed before launch. Inspect `managed-launch.json` for the unique requested GUID, and `managed-end.json` if present. Run `wsb list` locally. If that exact owned VM is still running, stop only it with `wsb stop --id <recorded-guid>`. Do not reuse that GUID or reopen the attempted job. If the process was interrupted, inspect the stale project lock locally only after verifying that no Origen process holds it. Do not delete a live lock. Never stop an unrelated VM.

For a separately reviewed job, the equivalent local-only command is:

```powershell
node src/cli.mjs sandbox-run JOB_ID $wsb $sha --reviewed --config $cfg
```

Only the local owner can invoke this command. MCP hosts still request preparation, not OS launch or shutdown. This deliberately retains an explicit local approval boundary. Existing manual preparation/verification/collection remains available. The managed flow checks the binary fingerprint before every invocation. It does not attest the binary's trust; the owner reviews its origin.

## 2. Schema validation

When `schema-validator` is configured, the reviewed Draft 2020-12 worker is now authoritative for **all approved upstream tool input schemas**, not just schemas that the internal validator rejects. Callback/task input already uses the same backend. It checks schema and argument validity without rewriting the input. The default bounded dependency-free validator remains available. Setup requires an explicitly reviewed Python executable and the matching locally installed `jsonschema` version (4.26.0 tested). No remote schema is fetched; foreign dialects, unsafe JSON values, oversized requests and unreviewed executable changes are rejected. There is a five-second worker deadline and bounded inputs/outputs. A configured but unavailable worker fails closed. This increases validation/discovery cost, especially with many tools; cache and process limits remain bounded. It is not unrestricted vocabulary or remote-reference support and is not an official MCP SDK certification.

## 3. Modern HTTP progress

With `serve-http --modern`, a `tools/call` carrying a valid progress token and accepting `text/event-stream` now opens an SSE response. Envelope and routing headers are checked first. Progress is correlated with the caller token and delivered before the original structured result. Numeric progress validation, count and message byte limits still apply. No automatic replay occurs on cancellation. Ordinary clients not requesting SSE retain JSON response behavior. Other modern features including `subscriptions/listen`, `x-mcp-header` routing, complete extensions, and official SDK interoperability remain pending.

## 4. Isolation boundary

The disposable VM is intentionally separate from live host Unity and Blender. Isolated mode refuses enabled upstream MCP servers and host project mutations. Mixed mode permits reviewed host MCP connectors and approved file operations; their code runs under host OS permissions and is **not** inside the VM. Job Objects are process/resource containment, not filesystem or network isolation. Complete AppContainer/restricted-token confinement of arbitrary live MCP processes cannot be claimed without an actual native implementation and integration tests. Windows EXE compilation, real ChatGPT normal Chat Mode connection, OAuth-provider interoperability, and independent security assessment remain release gates.

References:
- Microsoft Windows Sandbox CLI: https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-cli
- Windows Sandbox FAQ: https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-faq
- WSB settings: https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file
- MCP 2026-07-28 progress: https://py.sdk.modelcontextprotocol.io/migration/
