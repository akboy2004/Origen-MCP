# V38–V39 — local administration and release evidence

Based on the exact V37 archive; no modification to the running server, no new public listener, no remote PC agent, no dependency installation or paid service. Original rollback archive retained.

## V38: actual local administrator console
`admin_console.AdminConsole` combines the existing `LocalAdmin` and `LocalSecurityAlerts` on the exact same audited security instance and its owning main-thread asyncio event loop. Approval and resume require an independently supplied trusted deployment gate returning exactly True, plus absence of critical alerts. Revoke/pause do not depend on the release gate. A confirmed failed revocation pauses admission and reports failure rather than claiming success. The console uses explicit selected principal tag confirmations. Only pseudonymous registry tags/status/expiry and alert codes are displayed. No credential, shell, remote admin API, or hidden control. A principal tag is not a hardware ID. Users must voluntarily enroll and remain free to uninstall; central revocation blocks managed access only.

`DesktopAdmin` provides a Tk table, live audit count, alert display, approve/revoke/pause/resume controls and a cooperative UI loop. It is a local in-process component, not a standalone Windows service or provider login. The local host must be on the owning main thread with protected admin desktop access. A deployment gate is a trusted host decision, not a confirmation button or a saved report. Do not expose this controller through MCP or HTTP. Network probing is not done by the GUI; feed only reviewed monitor state from the trusted host. SQLite writes are synchronous. Closing the window does not stop the gateway or resume access. Existing executing editor commands cannot be undone by revoke/pause. If the host process is compromised, this console is not an independent security boundary.

Integration outline (trusted local host only): instantiate `LocalAdmin(security)` and `LocalSecurityAlerts(security, connectivity=reviewed_monitor)` for the same `AuditedManagedSecurity` used by `UnifiedHost`. Inside its owning main-thread asyncio loop, construct `AdminConsole(admin, alerts, actual_deployment_gate)` and `DesktopAdmin(tk.Tk(), controller)`; await `window.run()` alongside the host lifecycle. Gate must check independent actual provider/SDK/containment evidence; until then return False. Do not use a constant True outside fixtures. No actual host binding is included.

Eight new controller tests and 130 targeted inherited tests passed. Separate actual Tk window smoke test under Linux Xvfb exercised approve, resume, revoke, pause, active request denial and cooperative close using synthetic identities. Windows desktop and real identity provider are untested.

## V39: package verification and performance evidence
`verify_distribution.py` verifies manifest coverage, duplicate/case-colliding archive paths, traversal, symlink entries, bounded archive size and SHA256 hashes; optional independent expected archive SHA256 comparison. It does not extract archives, install software or certify the archive as safe. Internal hashes alone do not prove authenticity; obtain the expected digest independently. `local_security_benchmark.py` measures synthetic admission, one authorization and closure in existing base vs audited managed layers, with disposable local SQLite files and synthetic credentials. No actual remote protocol or V1 performance claimed. Eight new tests passed. See V39_BENCHMARK.json for 200-operation measurements; preserve durability rather than silently weakening audit writes for speed.

Run from the extracted staging package using the existing Python environment:
```
python verify_distribution.py /path/to/archive.zip --expected-sha256 <independently obtained digest>
python local_security_benchmark.py --operations 200
python -m unittest -v test_admin_console test_v39_verification
```

## Remaining release gates
Real original OAuth source and identity-provider MFA/passkey/PKCE lifecycle; actual SDK v1/v2 and remote callbacks/tasks/subscriptions/Apps rendering; actual Windows ACL, separate user and live editor containment; true provider registration with distinct device identities; actual cloud tunnel and cross-provider client reconnection; host dependency vulnerability audit; live V1 comparison, security/performance/long-duration stability testing. This environment has no installed `mcp`, `fastmcp` or `pip-audit`. No public activation or release approval. No full historical regression rerun. Version 39 is a consolidated staging candidate, not a final production installation.
