# V0.27 — Partial-capability upgrade

Local development preview, not complete MCP conformance, a complete OS sandbox, or verified ChatGPT/Unity connectivity. The original schema and approved upstream payloads remain unchanged in the normal tool path. Local task IDs and request-state handles are translated in native modern methods; original upstream identifiers are retained under explicit gateway metadata keys.

## Schema compatibility

The dependency-free validator now tracks successfully evaluated properties and array positions through local references, allOf/anyOf/oneOf, conditional/dependent schemas, contains, prefixItems and the unevaluated keywords. Limits still apply. It is not a complete 2020-12 implementation.

Optional fallback for **already reviewed and pinned upstream tools** whose schemas the built-in validator cannot handle: use a trusted local Python environment with an installed `jsonschema` 4.x library (tested here with 4.26.0). Review the interpreter and all dependencies; nothing is downloaded automatically. Resolve the actual executable path, not a symlink. Register locally:

```
node src/cli.mjs schema-validator ABSOLUTE_PYTHON_EXE 4.26.0 --reviewed --config PATH
node src/cli.mjs schema-validator off --reviewed --config PATH
```

The gateway fingerprints the interpreter, checks the reviewed library version, uses an isolated Python invocation, and validates in a separate process with 512 KiB input limit, five-second deadline, bounded output and up to four concurrent workers. On POSIX, the worker attempts CPU/address-space resource limits. The library cannot fetch remote references. Explicit non-local references and foreign dialects are rejected at schema locations; no arbitrary external retrieval, format assertion, custom vocabularies, or guarantee of exact ECMA regex compatibility. Actual libraries and interpreter environment must remain trusted. This is optional local fallback, not an official TypeScript SDK migration. Invalid input or unavailable worker blocks dispatch; no automatic fallback to weaker validation. Discovery schema checks are cached (256 entries), but call arguments are revalidated. Slow schemas may be rejected by the deadline. On this development host, process startup/import takes roughly 1–2 seconds per external validation; do not use it as the default for simple schemas. Built-in tools and elicitation forms still use the bounded internal validator.

## Native modern Tasks and form input

With `protocol-era ID modern-http --reviewed`, `modern-tasks ID on --reviewed`, `modern-input ID on --reviewed` and a modern downstream host (`serve --modern` or `serve-http --modern`), the modern host can use native `tasks/get`, `tasks/update`, `tasks/cancel` if it declares `io.modelcontextprotocol/tasks`. Creation returns a local task ID; `origen/upstreamTaskId` retains the original. Status, final result/error and poll interval validation are enforced. Poll waits at most five seconds; longer intervals are reported instead of sending a premature poll. Cancellation and updates remain locally approved, and cancellation is cooperative. Native form continuations return a local `requestState`, retaining the original upstream opaque state in `origen/upstreamRequestState`. A subsequent tools/call must match the original route and arguments and supply explicit answers, with fresh local approval. No replay of consumed handles. Tool-only adapters remain available. Native task control is same-owner and not multi-tenant. Restart recovery still uses the explicit receipt recovery tool. Modern URL elicitation, sampling/roots MRTR, prompt/resource MRTR, native modern subscriptions and legacy experimental Tasks are not fully implemented. Legacy stdio sampling and form elicitation now also validate returned payload shape and accepted answers. No automatic browser navigation or model sampling fallback.

## Automatic reviewed OAuth refresh

Acquire a rotating passphrase-vault bundle with known expiry using the V0.26 workflow. Disable the server first and use the same reviewed profile:

```
node src/cli.mjs oauth-auto-refresh ID on PROFILE --reviewed --config PATH
node src/cli.mjs oauth-auto-refresh ID off --reviewed --config PATH
```

Enable the server and restart the gateway. Opt-in refresh occurs only **before** a new request, within 30 seconds of expiry. It uses the reviewed issuer/token endpoint, same resource, profile hash, vault lock and existing rotation policy; no model request can enable it. A fresh access token requires no exchange. Failed/ambiguous exchange consumes the old refresh token locally; no automatic retry of refresh or game commands. No 401-driven tool replay. Concurrent competing writers fail closed. A changed configuration stops dispatch. Real providers must support rotating tokens and are unverified. Dynamic provider discovery, client registration, sender-constrained tokens, step-up auth and DPAPI refresh bundles remain unsupported. Remove the auto-refresh policy before changing vault binding; quarantine/restore removes this opt-in.

## Process and resource admission

```
node src/cli.mjs resource-budget '{"maxLocalServers":3,"minFreeMemoryMiB":2048}' --reviewed --config PATH
node src/cli.mjs resource-budget off --reviewed --config PATH
```

Example for a low-memory workstation. The optional limit checks measured host free memory before starting a local MCP or reviewed command and limits simultaneous local MCP process launches/connections. It is admission control, not a CPU/RAM quota, not per-process accounting, and not a guarantee of free memory after startup. The dashboard metrics endpoint includes gateway CPU time/RSS and host memory/load information. The host memory measure can differ from actual reclaimable memory or container quotas. POSIX stdio MCPs now launch in a separate process group and terminate normal group members when closed. Processes that escape the group may survive. Windows Job Objects/native OS process-tree containment and CPU/memory quotas remain pending; a working directory is not a sandbox. No real Windows or game engine verification was performed here.

## Remaining release blockers

Official SDK installation and independent conformance remain blocked by registry DNS. Full JSON Schema interoperability (including unrestricted vocabularies/refs and host-specific schema behavior), complete modern and legacy extensions, advanced sampling/elicitation, Windows Job Objects/sandbox, per-child resource quotas, real OAuth provider, actual ChatGPT normal Chat Mode / Unity / Blender, Windows EXE, independent security audit and long-duration real workload remain unverified or incomplete. This release must not be marked production-ready.
