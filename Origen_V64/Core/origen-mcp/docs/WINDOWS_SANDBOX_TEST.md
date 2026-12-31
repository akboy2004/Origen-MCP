# Origen MCP 0.30.0 — Windows Sandbox preview and PC acceptance test

**Native Windows VM execution has not been run in the Linux build environment.** The staging, review, policy enforcement, output collector and checksum checks have automated tests. This is not a claim of complete Windows host sandboxing, official MCP SDK compliance or ChatGPT normal Chat Mode availability.

## Requirements

- A patched Windows edition supporting Windows Sandbox (e.g. Pro, Enterprise, Education); not Windows Home. Hardware virtualization enabled and the optional Windows Sandbox feature installed; restart if required. See [Microsoft installation instructions](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-install/).
- Node.js 22 or later; no paid model API or npm dependency required for this test. Windows Sandbox is a Windows feature. Origen never changes Windows security settings or enables virtualization automatically.
- Approximately 3 GiB configured guest memory by default, plus host OS and Unity memory. Close heavy editors for the initial test on a 16 GB laptop. Guest memory is configurable within 2048–8192 MiB.
- Work with disposable project copies and keep independent backups. Do not use secrets or untrusted third-party binaries in the first test.

## 1. First test — no live game project or existing config touched

Extract the **source ZIP**, open PowerShell inside `origen-mcp`, then run:

```powershell
node --version
node src/cli.mjs --version
node src/cli.mjs probe
.\scripts\windows-sandbox-check.ps1
```

The last command creates a separate dummy Unity-layout directory and config in LocalAppData, selects isolated mode, stages a harmless script, verifies its hashes, and prints the absolute `run.wsb` path and a matching Collect command. It does not automatically launch a VM or execute the script on your host. Follow the printed steps:

1. Open the exact `run.wsb` in File Explorer. If the Windows feature is unavailable, stop; there is no unrestricted fallback.
2. Wait for the guest console's completion message. If it hangs, close the entire VM manually; do not claim execution success. Confirm Sandbox disposal.
3. Run the printed `windows-sandbox-check.ps1 -Phase Collect ... -Closed` command in the same source directory. It verifies the read-only inputs/config, collects bounded original output and checks the smoke marker. The `-Closed` flag is an explicit local owner assertion, not a cryptographic VM attestation.

The expected guest marker is `ORIGEN_SMOKE: read-only mapping blocked write; no default route; guest scratch write succeeded.` The host rechecks the exact canary and input hashes. A failure or missing output does not prove successful isolation. Save the actual report for troubleshooting.

The setup script respects PowerShell execution policy. If a reviewed script is blocked, use your permitted local execution policy or the manual CLI steps below; do not disable organizational policies. No administrator rights or feature changes are attempted by Origen.

## 2. Manual CLI setup on a disposable Unity project

Choose a separate config and disposable project path; do not bind your main working project for first tests. The directory must have `Assets`, `ProjectSettings` and `ProjectSettings/ProjectVersion.txt`.

```powershell
$cfg = Join-Path $HOME 'origen-sandbox-test.json'
node src/cli.mjs init --config $cfg
node src/cli.mjs project-bind 'D:\unity projects\india openworld game - test' write --reviewed --config $cfg
node src/cli.mjs sandbox-mode on --reviewed --config $cfg
node src/cli.mjs sandbox-smoke --reviewed --config $cfg
```

`init` does not overwrite an existing file. Use the exact job ID printed by the last command:

```powershell
node src/cli.mjs sandbox-verify JOB_ID --config $cfg
# Manually open the returned run.wsb, wait for the job, then close the entire VM.
node src/cli.mjs sandbox-collect JOB_ID --closed --reviewed --config $cfg
node src/cli.mjs sandbox-result JOB_ID --config $cfg
```

To stage your own reviewed PowerShell file instead of the smoke payload: `node src/cli.mjs sandbox-prepare .\reviewed.ps1 --reviewed --config $cfg`. Do not run that script directly on the host. A new job must be generated for every execution; never reopen a collected job.

## 3. Isolated vs mixed mode

- `sandbox-mode on --reviewed`: all upstream MCPs must be disabled. Gateway host command recipes, host project writes/patches and checkpoint saves are blocked. Project reading and approved VM job staging remain available. Use this for sandbox testing.
- `sandbox-mode mixed --reviewed`: keeps reviewed Unity/Blender MCP servers and approved project edits available on the actual host. Their executable code runs with host OS privileges, **not inside the VM**. Built-in host command recipes remain disabled. Use only trusted engines and a disposable project after first test.
- `sandbox-mode off --reviewed`: restores previous opt-in host command recipes and project controls; not an OS sandbox. Stop existing gateway instances before changing mode, then restart.

The local owner can still operate Windows and edit files independently of the Gateway. Isolated mode is a gateway policy, not a constraint on the entire PC. The Gateway's existing experimental Windows Job Objects limit reviewed host process resources, not host filesystem/network access. A live host Unity Editor cannot be both fully isolated in a separate VM and controlled as if it shared the host filesystem/network. This design intentionally separates the two paths.

## 4. Actual supported AI host connection

Run the separate bridge proof first: [Desktop bridge check](DESKTOP_BRIDGE_CHECK.md). Use the actual desktop host's supported local plugin installation, with the correct config path. Do not assume browser/mobile ChatGPT has access to local MCP servers. Normal Chat Mode availability on your specific account is not verified.

When the host can see Gateway tools, isolated or mixed mode exposes `origen_sandbox_prepare` (review exact PowerShell script, optional up to 12 named source text files, and memory) and `origen_sandbox_result`. It never silently calls an unrestricted local shell. Approve preparation in the same gateway's local dashboard, verify the job ID via CLI, open the `.wsb`, close it, collect locally and let the host call `origen_sandbox_result` with the job ID. The host may then inspect the original output. Native Python/Git are not installed in a fresh Windows Sandbox by this module. Unity and Blender are not copied into the VM. Automatic VM lifecycle and direct interactive stdio passthrough inside the VM are not implemented.

Example host prompt after connection is established:

> Call origen_sandbox_prepare with script `Write-Output 'ORIGEN TEST'` and no files. Return the actual jobId and configPath. Do not execute any command on the host. Once I have closed and collected the VM result, call origen_sandbox_result with that exact jobId and show its original output.

## 5. Security and limitations

The generated WSB turns off network, clipboard, vGPU, microphone, camera, printer redirection, and requests Protected Client mode. Only two fresh sibling folders are mapped: a read-only staged snapshot of approved text files (not the live Unity project), and a dedicated writable output directory. The guest script can write guest-local scratch. The bootstrap and original script bytes are staged with SHA-256 checks. It runs PowerShell inside the VM, not on the host. Guest-side timeout is 60 seconds for the payload process; it does not attest termination of all descendants. Close the entire VM after execution, including on failure. See [official configuration documentation](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file).

Writable shared output is a deliberately narrow host exposure, not a guarantee against disk exhaustion, malformed data, malicious guest output or VM vulnerabilities. Never add another mapped folder or enable networking/clipboard inside a job. The collector reads only fixed named, bounded single-link regular files after the owner confirms closure. It verifies input/config hashes, rejects redirected files and returns exact UTF-8 or base64 bytes (64 KiB per stream; larger streams withheld explicitly). Nothing is automatically executed or imported on the host. A collected guest exit code is untrusted reported data, not an attestation or proof of game state. Stop if there are unexpected files, mappings or results. Retain/clean the dedicated test directory manually after inspection and closure; never share source or output folders with secrets.

The package intentionally has no verified Windows EXE yet. Use Node source and the included Windows test script. Full Windows AppContainer/restricted-token confinement of live host MCPs, automatic isolated command orchestration, native Job Object verification, actual ChatGPT–Unity integration and independent security audit remain release gates.

V0.31 addition: the optional managed local owner command and its experimental native verification are documented in [MANAGED_SANDBOX_AND_VALIDATION.md](MANAGED_SANDBOX_AND_VALIDATION.md). Manual instructions above remain valid. The managed flow does not remove the explicit owner disposal confirmation before collection.
