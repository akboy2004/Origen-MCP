# Verification

Run `npm test` (Node 22+), then `npm run benchmark` from the source checkout. The tests use synthetic child processes and loopback endpoints; they never access external user services. `python tests/browser-smoke.py` is optional and requires Python Playwright and Chromium. The build environment's browser policy blocked loopback navigation with `ERR_BLOCKED_BY_ADMINISTRATOR`, so the UI smoke test is not a pass. Run on an authorized local test device without disabling security controls.

For each real host, record the app version, OS, exact configuration (redact secrets), actual tool trace, expected/actual result and whether the disposable project changed. Start with ping and read-only inspection, then only explicitly approved safe writes in disposable projects. Test denial separately. Never count synthetic fixtures as Blender/Unity integration evidence.
