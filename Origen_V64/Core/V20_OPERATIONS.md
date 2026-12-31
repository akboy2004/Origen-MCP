# V20 — Desktop dashboard and encrypted credential vault

This is an additive, opt-in release. It leaves V19 Python files and the V1 rollback package byte-identical. No remote admin endpoint, software install, MCP tool restrictions, automatic migration, or public deployment is enabled. The original gateway still needs real OAuth and Windows acceptance testing.

## Live desktop dashboard

Use the existing Python environment with Tkinter available. For system metrics, psutil is optional (the V19 monitor is reused). No web server or listener is created. Example:

```powershell
python .\live_dashboard.py --interval 3
```

To display reviewed MCP configuration and supervisor status, use actual paths:

```powershell
python .\live_dashboard.py --config .\mcp-config.json --state .\state --status .\local-supervisor.status.json --interval 3
```

Add `--gpu "C:\actual\path\nvidia-smi.exe"` only for a locally reviewed executable. CPU, RAM, cumulative network bytes, optional GPU utilization/VRAM/temperature, and last recorded supervisor state are refreshed in worker threads. Unavailable readings are explicitly labelled. The server table shows approval and pooling, not confirmed connectivity. Select an approved server and explicitly confirm the probe to initialize and list the first page of tools. This does not call tools, but launching a STDIO executable can itself have side effects. Dashboard uses the existing process environment for that probe; it does not automatically unlock vault credentials. Existing manager CLI remains the way to import, approve and roll back. Start/stop/restart controls and full live gateway telemetry are not yet part of this GUI. Closing it does not stop a running gateway; an already-started probe may finish or time out after closing. No secret values, URLs or command arguments are shown.

## Encrypted local credential vault

Requires the free `cryptography` Python library in a reviewed environment. No automatic installation, paid API or plaintext fallback. AES-256-GCM authenticates ciphertext; scrypt (N=65536, r=8, p=1) derives a key from a passphrase with fresh random salt; each write uses a fresh nonce. Use a strong unique passphrase, keep a private encrypted backup and protect the parent directory with OS permissions. On POSIX, the vault and lock must be owned by the current user with no group/other access; on Windows, create an owner-only directory and review its ACL before use. Windows ACLs are not automatically verified or configured. The same-user process is trusted. A compromised OS or same-user malware can read unlocked process memory; Python cannot guarantee memory erasure. Deleting a slot does not securely erase prior backups, nor revoke a provider token. Restoring an older encrypted file is possible; there is no trusted monotonic anti-rollback counter. Rotate/revoke credentials at the upstream provider when necessary.

Create a private directory locally (on Windows use an owner-only ACL, not a shared or synchronized directory). From the package folder:

```powershell
python .\credential_vault.py --vault "$HOME\OrigenPrivate\secrets.bin" init
```

Retrieve the configuration SHA-256 from the reviewed manager preview. The approved configuration continues to use `${env:NAME}` references, not literal credentials. Store credentials under the exact config SHA-256, server ID and referenced name. Substitute the actual digest and server:

```powershell
python .\credential_vault.py --vault "$HOME\OrigenPrivate\secrets.bin" set --config-sha256 <ACTUAL_SHA256> --server blender --name API_TOKEN
python .\credential_vault.py --vault "$HOME\OrigenPrivate\secrets.bin" list
```

Replace `<ACTUAL_SHA256>` with the actual hexadecimal digest (without angle brackets). Passphrases and values are prompted without echo, never passed as command arguments. `list` prints only scope identifiers, never secret values; `remove` accepts the same scope arguments as `set`. No global environment modification. Changed configurations require reapproval and deliberate provisioning of the corresponding new scope. Do not add secrets to MCP arguments, screenshots, source code, public repositories or the generated host reports.

The optional `vault_gateway.open_gateway(security, config, state, server, vault, password)` trusted-host helper constructs an existing IntegratedGateway for exactly one approved server, resolving only its required env/header references from its matching vault scope. It does not launch the connector or replace any existing host verifier. `security` must be the real trusted GatewaySecurity instance; the host must still pass a real verified access-token callback to dispatch. The helper is NOT registered as an MCP tool and must not be made remote-callable. Supply the password from a trusted local unlock flow; do not pass it over MCP. Reopen the runtime after changing credentials; established sessions/connectors may retain old credentials in memory until closed. Automatic unattended startup with vault unlock, key rotation and OS-native secure storage integration remain future work. Actual Windows and SDK vault integration is not yet verified.

## Evidence

20 new automated tests passed, plus 57 targeted inherited tests (77 fresh distinct tests total). The Tk desktop window was created and sampled under Linux Xvfb, with actual local CPU and RAM readings. Crypto tests exercised real AES-GCM/scrypt; integration factory checks use mocks. No real Windows desktop, NVIDIA GPU, OAuth provider, Blender scene, or public gateway was modified or tested in this release. All inherited tests outside the targeted set remain historical. Public release remains blocked.
