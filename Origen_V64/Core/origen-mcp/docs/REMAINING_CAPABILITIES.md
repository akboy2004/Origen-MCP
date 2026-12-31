# V0.28 — reviewed advanced input and process containment

This version extends the existing V0.27 subsets. It is not a claim of full MCP SDK conformance or a verified ChatGPT–Unity integration. All existing data forwarding limits and local approval rules remain in force. Sampled tool-use blocks are data: this gateway never executes them implicitly.

## 1. Advanced legacy callbacks (opt-in)

For a trusted local stdio server:

```powershell
node src/cli.mjs host-callbacks unity advanced --reviewed
```

The upstream and host must negotiate support for sampling tools and URL elicitation. URL requests require HTTPS and a legacy elicitation ID. The user must review the exact request and response. URL acceptance means consent, not proof that the browser flow succeeded. The gateway does not open URLs, accept credentials through the URL response, or automatically repeat a tool call. Legacy URL completion notifications are not yet bridged. The existing `both`, `sampling`, `elicitation`, and `off` settings retain their previous narrower semantics.

Tool-enabled sampling validates the catalog, basic content, tool-choice mode, tool-use IDs, result correspondence and supported input schema before forwarding a sampled tool-use response. Recursive/unsupported callback schemas still fail closed; the optional project schema validator is not a general callback validator. Callback context sharing and nested task sampling are not supported. Explicit approval is required in both directions; the gateway does not provide an AI model or execute sampled tools itself.

## 2. Modern HTTP multi-round input (opt-in)

Disable the configured server first, select the modern HTTP protocol, and enable the additional reviewed modes:

```powershell
node src/cli.mjs disable unity
node src/cli.mjs protocol-era unity modern-http --reviewed
node src/cli.mjs modern-input-modes unity url,sampling,sampling-tools --reviewed
node src/cli.mjs enable unity --reviewed
```

`modern-input-modes unity off --reviewed` removes extra modes while retaining the form-only setting; `modern-input unity off --reviewed` disables the entire feature. This extends the existing form answer validator for modern `input_required` and task input updates. Modern URL mode does not use a legacy elicitation ID. The original tool name, arguments, opaque upstream state, and reviewed response objects are retained, subject to existing limits and ID mapping. A consumed handle cannot be reused. Native modern input is used only when the host advertises the configured input modes; otherwise use the existing tool fallback. The gateway does not autonomously fabricate a host response or execute a sampled tool. Modern tasks and subscriptions remain a subset; native task input capability filtering and full extension interoperability still require independent testing.

## 3. OAuth discovery and public-client registration

These are **local CLI actions**, not model tools, and are not triggered automatically by untrusted HTTP challenges. Use a disabled remote HTTP server with its vault already bound. Review both exact metadata URLs and expected issuer first. Example `discovery.json`:

```json
{
  "issuer":"https://auth.example.org/tenant",
  "resourceMetadataUrl":"https://mcp.example.org/.well-known/oauth-protected-resource/mcp",
  "authorizationMetadataUrl":"https://auth.example.org/.well-known/oauth-authorization-server/tenant",
  "clientId":"my-registered-public-client",
  "scopes":["read"],
  "redirectPort":49152
}
```

```powershell
node src/cli.mjs oauth-discover remote discovery.json --reviewed
```

Review the returned `profile` object and save it as a separate JSON file before `oauth-acquire`. The gateway validates the exact resource, issuer, same-origin endpoints, S256, authorization-code support and public-client authentication where advertised. No redirects, credentials, or automatic discovery beyond reviewed metadata URLs.

If the provider explicitly advertises public dynamic registration, `oauth-register remote registration.json --reviewed` is a separate action. The JSON contains `discovery` (as above but without `clientId`, with a fixed unprivileged `redirectPort`), `registrationEndpoint` (exact reviewed advertised HTTPS endpoint on issuer origin), and `clientName`. Only a public client with `token_endpoint_auth_method: none` and the exact loopback redirect URI is accepted. Registration POST is sent once; on an ambiguous network failure inspect the provider before retrying. No secret, registration access token, or registration management URI is printed. Real-provider interoperability, automatic challenge discovery, client ID metadata documents and confidential client flows remain unverified or unsupported.

## 4. Linux per-process kernel limits

On Linux, configure a **disabled** local stdio server with:

```sh
node src/cli.mjs process-limits unity '{"cpuSeconds":60,"addressSpaceMiB":4096}' --reviewed
```

The local execution profile JSON can also contain `processLimits`. The trusted `/usr/bin/prlimit` wrapper applies hard and soft `RLIMIT_CPU` and `RLIMIT_AS` before the executable starts. The latter is virtual address space, not RSS. Normal descendants inherit the limit; there is no aggregate job memory/CPU cap on Linux. The trusted launcher must be root-owned, canonical and not group/world writable. Unsupported systems or missing launcher fail closed. Use appropriate limits for Node/Unity; these are not a security sandbox, and privileged processes may exceed or escape the intended policy.

## 5. Windows Job Object launcher — experimental, native test required

On Windows 10/11, with a locally reviewed native Python executable:

```powershell
node src/cli.mjs execution-hash 'C:\path\to\python.exe'
```

Use its SHA-256 and full path in a locally reviewed profile, e.g. in PowerShell:

```powershell
$job = '{"python":"C:\\path\\to\\python.exe","sha256":"REPLACE_WITH_ACTUAL_64_HEX_DIGEST","jobMemoryMiB":4096,"jobCpuSeconds":600,"maxProcesses":16}'
node src/cli.mjs windows-job unity $job --reviewed
```

Disable the server before editing the profile. An execution recipe can also carry `windowsJob`. Do not combine this with Linux process limits or bubblewrap. The experimental launcher uses `STARTUPINFOEX`, a handle list restricted to stdin/stdout/stderr, and creation-time `PROC_THREAD_ATTRIBUTE_JOB_LIST`. It sets kill-on-close and optional aggregate job committed-memory, user-mode CPU-time and active-process limits. The Python interpreter is pinned; if any API or launcher check fails, no unrestricted fallback is attempted. The target still has the current user's filesystem and network access. A Job Object is **not** AppContainer or a security-token sandbox. Only use this on a disposable project after native acceptance tests pass.

Run `python -I tests/windows_job_test.py` on Windows. Four native tests cover stdio and job membership, aggregate process count, memory allocation, and descendant termination after wrapper exit. The Linux environment skips these tests. The Windows installer source now includes the optional helper scripts; EXE compilation and Windows native checks remain unverified.

## Release boundary

- No registry access for official MCP SDK (DNS error), no independent official conformance test.
- The reviewed Python JSON Schema 2020-12 backend remains available for upstream tool arguments; remote refs intentionally disabled and no general callback schema migration.
- No complete filesystem/network sandbox on Windows; no production readiness claim.
- ChatGPT normal Chat Mode availability depends on host permissions and actual local plugin support. No actual Unity/Blender or account-side host test here.
- Advanced sampling, URL flow and public-client registration tested against synthetic endpoints only; no real provider claims.
