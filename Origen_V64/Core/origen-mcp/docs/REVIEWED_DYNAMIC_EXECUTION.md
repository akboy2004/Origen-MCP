# Reviewed dynamic execution — v0.23.0

This release extends fixed execution recipes with an **explicit local opt-in** for per-call argument suffixes. It is not an OS sandbox, unrestricted terminal, or proof of ChatGPT host support. Existing fixed recipes stay fixed. The gateway does not use an intermediate AI model or rewrite supplied code.

## Windows setup (PowerShell 7 example)

Use a disposable Unity project and an already bound, write-enabled test configuration. Run from the extracted source directory. `$cfg` must point to the configuration used by your MCP host. Resolve the absolute canonical native executable path locally; Python launchers/Windows Store aliases and symbolic links may not pass the existing executable checks.

```powershell
$cfg = "$HOME\.origen-mcp\game-test.json"
$python = (Get-Command python.exe).Source
$recipe = @{id='python-reviewed'; description='Run locally reviewed Python code'; command=$python; args=@('-I','-X','utf8','-c'); argumentMode='reviewed-suffix'; timeoutMs=30000; maxOutputBytes=65536}
$recipe | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8NoBOM .\python-reviewed.json
node src/cli.mjs execution-add .\python-reviewed.json --reviewed --config $cfg
node src/cli.mjs execution-list --config $cfg
```

Restart the MCP host. Ask it to call `origen_execution_run_reviewed` with `{"id":"python-reviewed","args":["print(sum(range(101)))"]}`. In the authenticated local dashboard verify the exact executable, complete argument list, project cwd, fingerprint and risk warning before approving once. Expected stdout is `5050` plus newline. Do not treat an AI's textual claim as proof of execution.

Optional locally reviewed profiles can use a trusted canonical `pwsh.exe` with prefix `['-NoProfile','-NonInteractive','-Command']` or a trusted `git.exe` with prefix `['--no-pager']`. A harmless first PowerShell test is `Write-Output 'origen proof'`; a Git test is `status --short`. Windows-specific argument parsing and environment behavior are not verified here; minimal environment may prevent some commands from working. Never enable arbitrary shell profiles on a sensitive project. Do not use encoded/obfuscated commands for review. Python `-I`, PowerShell `-NoProfile` and Git prefixes do **not** provide OS isolation. Any approved interpreter command can execute other code and access files outside the project using your account's permissions. Git configuration, hooks, helpers and project scripts can also execute code. Back up the project separately.

## Contract

- Only local registration using `execution-add ... --reviewed` can enable `argumentMode: reviewed-suffix`. No MCP tool changes that mode or chooses a different executable, working directory, environment or timeout.
- Dynamic route accepts a recipe ID and an array of exact string suffix arguments. Up to 16 new arguments, 2048 UTF-16 code units each, 8192 UTF-8 bytes for serialized suffix; combined argv is limited to 32 items and a conservative 24000-code-unit quoting budget. Reject NUL and unpaired surrogates in dynamic strings. The prefix remains unchanged. The dynamic recipe cannot be called through the old fixed route or smart dispatcher.
- Full resolved invocation is copied before approval and reverified before spawn. One approval per call. Existing executable fingerprint, project binding, command serialization, cancellation, timeout, config guard and no-retry protections apply. Fingerprinting does not secure dependencies or eliminate all local races.
- Results include stdout/stderr, independent encoding labels (`utf-8` or `base64`), exit code, termination reason and `outputLimitReached`. Valid UTF-8 includes a leading BOM if present; invalid UTF-8 and partial multibyte output are base64 encoded rather than lossy replacement. Decode base64 to recover captured bytes exactly. This does not recover bytes beyond the configured combined output budget (1–64 KiB). No AI summarization.
- Output is untrusted and may contain secrets. The process runs as the local OS user, not as a sandboxed project-only process. Windows descendant-process containment is still missing. A cancellation or timeout does not roll back effects. Remove the recipe with `execution-remove ID --reviewed` and restart; rebinding/unbinding removes recipes.

## Tests and remaining gaps

Linux tests run actual Node, Python and Git subprocesses, check exact argument snapshots and non-UTF-8 byte fidelity, and exercise approval denial and existing policy boundaries. Windows PowerShell and actual ChatGPT/Unity tests remain pending. This batch does not implement SDK migration, 2026 protocol, sampling/elicitation, OAuth, standard MCP Tasks, or a complete OS sandbox. Git execution is via the generic reviewed runner, not a separate native Git integration.
