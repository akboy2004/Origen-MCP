# Controlled local execution — V0.13

This is an opt-in command recipe runner, **not a Codex-equivalent sandbox or arbitrary terminal**. Only the local operator can register a recipe. The AI can select a recipe ID, but cannot change executable, arguments, working directory, environment or limits. Every run requires a fresh approval in the authenticated local dashboard. Existing read-only MCP and project permissions are unchanged.

## Windows quick start

Use a disposable copy of your Unity project for initial tests. Node.js 22+ is required. Run PowerShell from the extracted source directory. If you already have an Origen configuration, use its existing path; the example uses a new separate configuration.

```powershell
$cfg = "$HOME\.origen-mcp\game-test.json"
node src/cli.mjs init --config $cfg
node src/cli.mjs project-bind "D:\unity projects\india openworld game-test" write --reviewed --config $cfg
$exe = (Get-Command node.exe).Source
$recipe = @{ id = 'node-version'; description = 'Show installed Node version'; command = $exe; args = @('--version'); timeoutMs = 10000; maxOutputBytes = 8192 }
$recipe | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8NoBOM .\local-recipe.json
node src/cli.mjs execution-add .\local-recipe.json --reviewed --config $cfg
node src/cli.mjs execution-list --config $cfg
node src/cli.mjs client-config generic --config $cfg
```

`utf8NoBOM` is PowerShell 7 syntax. In Windows PowerShell 5.1, use `[IO.File]::WriteAllText((Join-Path (Get-Location) 'local-recipe.json'), ($recipe | ConvertTo-Json -Depth 5), [Text.UTF8Encoding]::new($false))` instead. Choose your actual disposable project path; the example path is not created by these commands. A valid Unity layout is required. Do not rebind an existing project unintentionally: rebinding removes command recipes, and backups remain on disk.

Load the generated stdio configuration in a supported MCP host. Restart the host when config changes. The private dashboard URL is printed to stderr by the gateway; don't share its token. In the AI conversation, request `origen_execution_list`, then `origen_execution_run` with `{"id":"node-version"}`. Review the exact executable, arguments, project path, fingerprint and risk notice in the dashboard, then approve once. The actual process stdout/stderr and exit code should be returned. A generated answer is not evidence of execution. ChatGPT Desktop compatibility still requires actual host testing.

### Additional locally registered recipes

Use only trusted, reviewed programs. A Python recipe can use a canonical absolute Python executable and fixed arguments such as `-I`, `--version`. A build or test recipe can point to a trusted local tool with fixed arguments. The runner deliberately does not provide an arbitrary script evaluator, shell command textbox, AI-specified arguments, automatic installers, or automatic retry. Unity batch-mode builds and PowerShell recipes have not been verified; do not run them against the open production project until a disposable copy and engine-specific safety checks pass. A build command can run project code, including editor scripts.

Remove a recipe locally:

```powershell
node src/cli.mjs execution-remove node-version --reviewed --config $cfg
```

## Execution behavior

- Up to 16 profiles bound to the exact approved project directory identity, only in write mode.
- Absolute canonical executable path, SHA-256 at registration, before approval and immediately before dispatch. Windows requires `.exe`; no implicit shell. Fingerprint does not cover executable dependencies, project scripts, or dynamic libraries.
- One pending or active command per gateway. The existing workspace lock serializes command dispatch and gateway file edits for the same binding. Other processes/independently bound projects can still write concurrently.
- Minimal inherited environment (Windows system directory variables only); no input stream, no arbitrary env forwarding.
- 100 ms–120 s timeout, combined output budget 1–64 KiB, no retries. Over-budget output requests termination. Results include status, exit code, elapsed time, stdout/stderr, captured bytes, and whether direct-process exit was observed. Output may contain untrusted or sensitive data; inspect recipes before allowing transmission to an AI service.
- Cancellation/emergency stop and live configuration changes request termination. POSIX process group termination is best effort, and escaped descendants are not guaranteed stopped. Windows only stops the direct child; Windows Job Objects or equivalent OS containment are pending. If direct exit cannot be confirmed, the gateway reports `termination-unconfirmed` and closes. Review processes manually before restarting. Cancellation does not undo effects.
- Gateway file-edit backups do not cover external recipe mutations. Create a separate project snapshot before running mutating commands. Use trusted programs only: command recipe approval, cwd and hash pins are not an OS security boundary. There is still a local race between verification and spawn; executable dependencies are not pinned.
- Audit metadata records recipe ID and status, not command output. Local config and approval previews contain full arguments: do not put secrets into arguments. Rebinding/unbinding and quarantined restore remove execution recipes.

## Verified vs pending

Linux tests exercise actual Node and Python subprocesses, local HTTP MCP invocation, authenticated dashboard approval, timeout, output limits, config revocation, emergency stop, and shared workspace lock. No Windows PowerShell/Unity execution, full terminal, OS sandbox or actual ChatGPT host compatibility is asserted.

**V0.23 update:** The fixed-only behavior above remains true for existing recipes. An explicit local opt-in now supports per-call reviewed argument suffixes; see [reviewed dynamic execution](REVIEWED_DYNAMIC_EXECUTION.md).
