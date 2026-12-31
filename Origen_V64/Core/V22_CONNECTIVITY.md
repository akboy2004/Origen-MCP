# V22 — Optional connectivity configuration

V22 adds a local-only plan generator and a real Cloudflare locally-managed named-tunnel configuration writer (`connectivity.py`). It does not install third-party clients, create accounts, buy domains, set DNS, change firewall rules, start or expose a tunnel, modify the working gateway, or claim public release approval. All previous Python files are unchanged. The generated plan is not a signed approval, and a hash is not proof that an executable is trustworthy.

## Supported routes

- Cloudflare named: existing Cloudflare-managed domain, existing locally managed tunnel UUID and its tunnel-scoped credentials file; stable hostname while the provider, DNS, tunnel and host work. JSON-formatted YAML with a single exact hostname, HTTP loopback origin and catch-all 404. All paths for that hostname go to the dedicated gateway so OAuth discovery and callback routes can function. This is not path-based auth: never point it at an admin dashboard, mixed service, or local-trust native STDIO mode.
- Cloudflare quick: temporary testing URL, no SSE and 200 concurrent in-flight requests. Use only a dedicated synthetic staging service, not the working modelling gateway. No guarantee of a stable URL.
- Tailscale Serve: private tailnet, explicit ACLs; not directly reachable by a normal cloud ChatGPT connection.
- Tailscale Funnel: separate public alternative, beta, provider-defined bandwidth limits and ts.net hostname. Review free-plan eligibility; personal and business usage may differ. Public OAuth review required here too. Existing Tailscale sharing configuration must be reviewed before using either option; no automatic reset or failover.

## Local usage (Windows PowerShell; placeholder paths/host/UUID)

Use a separately extracted candidate, not the V1 directory. Obtain the executable from the official vendor and verify its provenance and version. Do not download automatically. For named mode, create a private configuration directory and set Windows owner-only ACLs manually before writing; POSIX checks file and directory ownership/mode. Keep credentials out of the repository and all uploaded reports. A tunnel credentials file is distinct from account-wide cert.pem. The planner does not read or validate its secret contents; ensure the credential actually belongs to the selected UUID.

```powershell
python .\connectivity.py cloudflare-named --binary 'C:\Program Files\cloudflared\cloudflared.exe' --port 8767 --host mcp.example.com --tunnel-id aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee --credentials 'D:\PrivateOrigen\tunnel-credentials.json' --config 'D:\PrivateOrigen\origen-tunnel.yml'
```

Review the plan locally. Repeat with `--write-config` to create a new file (no overwrite). Output contains paths and hostnames, not secret contents; keep it local. The plan includes `validate_argv` and `launch_argv` as argument arrays, not shell strings. Do not pass them to a shell as untrusted text. Validate ingress using the reviewed cloudflared executable and `validate_argv`. The actual cloudflared executable is not installed/tested in the build environment. Configure the DNS route only after checking it does not replace an existing service; follow the official locally managed tunnel setup. The provided `launch_argv` is for manual use ONLY after the actual gateway release gates pass and the public URL has been correctly configured in OAuth. The negative loopback checks in `security_probe.py` are useful but are not sufficient to approve public access.

For a private route preview:

```powershell
python .\connectivity.py tailscale-serve --binary 'C:\Program Files\Tailscale\tailscale.exe' --port 8767
```

The preview is non-executing. After owner review, use the vendor foreground command on a dedicated endpoint, with OAuth still enabled. Review `tailscale serve status` and `tailscale funnel status` first. Use the vendor's documented stop mechanism for the exact new foreground session; never reset or stop unrelated services. Do not use a private-mode configuration as a public failover. For a public alternative, `tailscale-funnel` only produces a plan and must go through the same public gate. For a quick fixture preview, choose `cloudflare-quick` and a dedicated fixture port.

## Security and compatibility

No new MCP protocol proxy or content filtering is inserted. Origin remains on loopback and the tunnel provider handles HTTP transport, which may still have timeout, size, SSE or bandwidth limitations. Configure the public OAuth issuer/resource URL, exact registered callback URLs, and trusted proxy handling. Do not trust arbitrary forwarded identity headers. Disable caching/interactive proxy challenges on protocol and OAuth routes as needed without weakening gateway authentication. Do not expose management, vault, local native execution, arbitrary code tools without containment, or any unrelated local services. Actual auth, provider, SDK, client, Windows and public penetration tests remain blockers. No automatic DNS, startup, renewal, migration or public failover is implemented by this module. A stable URL is not guaranteed uptime.

Zero additional service fees are conditional on existing hardware/internet, existing domain for Cloudflare named mode, free-plan eligibility and provider limits. No paid service activated. Domain purchase/renewal, electricity or business plan requirements can incur costs. No guarantee of free unlimited public connectivity.

## Evidence
17 new local tests, 67 targeted inherited tests; no real tunnel or provider account used. Test fixture executable is never executed. Tests verify exact route, loopback-only port, no overwrite, no secret content export, tampered plan, changed executable and permissions. No real public deployment or external security test. Older test results remain historical except those rerun. Review RELEASE_GATE.md before any public operation.

Official references:
- https://developers.cloudflare.com/tunnel/features/locally-managed-tunnels/create-local-tunnel/
- https://developers.cloudflare.com/tunnel/features/locally-managed-tunnels/configuration-file/
- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- https://tailscale.com/docs/features/tailscale-serve
- https://tailscale.com/docs/features/tailscale-funnel
- https://tailscale.com/pricing
