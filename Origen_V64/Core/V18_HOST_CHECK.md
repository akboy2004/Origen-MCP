# V18 — consolidated host acceptance

All V17 files except the regenerated integrity manifest are preserved byte-for-byte. No runtime behavior changes. Seven new diagnostic tests and fifteen inherited staging/SDK tests passed in this environment. Real SDK absent; see V18_LOCAL_REPORT.json. This release is not production-approved.

Extract to a separate private folder on the Windows PC. Open PowerShell there. Run using the exact existing gateway Python environment:

```powershell
python .\host_acceptance_all.py --root 'D:\OrigenMCP\oauth-test' | Out-File -Encoding utf8 .\HOST_REPORT.json
```

If the gateway is still launched with the previously recorded `uv run --no-project --with fastmcp==4.2.9`, use its existing cached environment (only if that remains the actual working launch command):

```powershell
$uv = "$env:USERPROFILE\.local\bin\uv.exe"
& $uv run --offline --no-project --with 'fastmcp==4.2.9' python .\host_acceptance_all.py --root 'D:\OrigenMCP\oauth-test' | Out-File -Encoding utf8 .\HOST_REPORT.json
```

If offline resolution fails, do not update or install anything automatically; use the exact existing interpreter. Exit code 2 is intentional because release gates require human and host verification. Inspect HOST_REPORT.json before sharing; package versions and hashes are included but source contents, .env values, and credentials are not deliberately exported. Default mode does not call a real gateway; SDK smoke starts only a bundled fixture. Optional `--audit-dependencies` uses existing pip-audit and network. Optional `--probe-loopback http://127.0.0.1:8768/mcp` sends a small set of anonymous/invalid-token requests only to an explicitly approved local staging endpoint. Do not use on public or third-party servers. No automatic install, update, deployment or source overwrite. The actual OAuth source, provider integration, Windows isolation and real-client parity still need review. Share reviewed, secret-free source files separately if available. Keep V1 running until live candidate acceptance passes.
