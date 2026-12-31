# V19 — Local operations (opt-in)

The V18 package is retained. This release adds three independent operations features, not a replacement MCP gateway. No network listener, OAuth change, tool filtering, tool replay, public tunnel, software installation or task registration happens automatically. All pre-existing public release blockers remain.

## Start and recover a reviewed HTTP gateway

Keep the original working installation. Use an independently reviewed staging server first, with a different **actual configured** loopback port. The `--port` option is an advisory conflict check, not a server port override. The supervisor runs an already reviewed Python entry point without extra arguments, with its directory as cwd and the inherited environment. It is not suitable for STDIO MCP servers, which require stdin for their protocol. If your server needs a custom launcher, arguments, or an activated environment, preserve the working launcher and do not use this mode until adapted.

From a separate package directory, with the correct gateway Python interpreter/environment active (replace the example path and port with the actual staging entry and configured port):

```powershell
python .\host_supervisor.py init --config .\local-supervisor.json --entry "D:\OrigenMCP\staging\professional_server.py" --port 8768
python .\host_supervisor.py run --config .\local-supervisor.json
```

Configuration creation is exclusive and stores only local paths, entry/interpreter SHA-256 and restart parameters. Keep the local config directory private and owner-controlled. No credentials belong in it. The configuration pins the interpreter and entry, not transitive imports; filesystem integrity/ACLs and the actual gateway still require review. No configuration is accepted from a remote MCP request. Restart on nonzero process exit, up to three restarts per rolling five minutes by default, exponential backoff starting at five seconds, capped at 120 seconds. Clean exit stops. Occupied port stops without killing the existing listener. OS advisory lock blocks duplicate supervisors using the same local config. A competing process may bind the port after the check; the real gateway must enforce loopback binding itself. No request retry or replay. Restart only recovers the gateway process, not an interrupted tool or unsaved Blender work. It is not a full process-tree sandbox or a hang detector. Ctrl+C may terminate the child process; save work first. Status is the last recorded transition, not proof of live identity. A supervisor crash may leave an orphan process; do not kill unknown processes or automatically recover edits.

## Live local monitoring

```powershell
python .\host_monitor.py --status .\local-supervisor.status.json --watch 3
```

CPU, RAM and cumulative network byte counters use psutil if already available (free open-source optional package, not installed by this release). If missing, monitor reports that rather than inventing numbers. GPU telemetry is opt-in through an independently reviewed absolute nvidia-smi executable path, supplied as `--gpu "C:\actual\path\nvidia-smi.exe"`. GPU utilization, VRAM and temperature are returned when the driver supports those fields; unsupported values may cause GPU metrics to be unavailable. The command is local, no upload or network listener. This is a live JSON/terminal view, not a live browser GUI. V19_MONITOR_SAMPLE.json is from the Linux test environment, not the user's PC.

## Windows startup at current-user logon

Only after staging works interactively, save all work and verify the reviewed server's credential configuration and that login-time environment is adequate. No credentials are stored in the scheduled task. The following command is optional, registers a task only when you explicitly run it, and refuses to overwrite an existing task. It does not elevate or start a tunnel. `-WhatIf` previews registration; remove it only after review.

```powershell
.\Register-LocalStartup.ps1 -Python "C:\actual\venv\Scripts\python.exe" -Config "D:\actual\V19\local-supervisor.json" -WhatIf
```

Disable the exact task in Windows Task Scheduler to prevent future startup. Stop an existing supervisor only after saving work. Task registration and Windows ACL behavior require Windows host testing; this script was not executed in the Linux build environment. A scheduled task may not inherit interactive shell-only credentials; do not work around this by writing secrets to task arguments or disabling auth.

## Evidence and remaining blockers

39 fresh tests pass (17 new, 22 inherited targeted tests). Recovery tested using real local Python subprocesses; GPU parser tested with fixture output. Windows Task Scheduler, Windows process isolation, real GPU, actual OAuth integration, encrypted vault, durable task protocol, browser dashboard, permanent Cloudflare and alternative public connectivity, full MCP SDK and client conformance remain incomplete. No full inherited regression run in this iteration. The existing V18 Python files and V1 rollback ZIP are unchanged. Do not expose this candidate publicly until real release gates pass.
