# V31 — Safe local integration and approval boundary

The user asked to finish all partial features, but to disclose security-sensitive changes first and obtain approval before adding them. This candidate deliberately makes no changes to authentication, external routing, process launch privileges, MCP callback execution, editor isolation, or public network exposure. No live server or project has been modified. The old V1 backup is unchanged. All previous Python sources are preserved.

## Delivered
- `operations_overview.py`: local read-only desktop overview combines CPU/RAM/network totals, network rate, last reported supervisor state, reviewed MCP routes, installed SDK family, and selected saved host acceptance evidence in three tabs. No network listener, GPU executable launch, SDK import, process control or tool calls. Optional JSON output. No automatic read of arbitrary logs, .env or vault. Only explicit local inputs; route IDs are displayed, so review before sharing. The previous explicit GPU monitor and start/stop tools remain available separately and unchanged. This is not a complete integrated control dashboard.
- `offline_payload_check.py`: generates two deterministic real synthetic RGB PNGs, text, metadata and structured JSON; serializes/deserializes the result and compares complete native content, order, image bytes and structured content. 1536x1536 images produced 18,888,864 encoded bytes with exact parity. This is local JSON processing, NOT network throughput, actual SDK or ChatGPT fidelity verification.
- 12 new tests and 84 targeted inherited tests passed. Desktop smoke test passed under Xvfb on Linux. Windows and actual remote SDK not tested. Full previous suite was not rerun. No new dependency or paid service added.

## Run
```powershell
python .\operations_overview.py
python .\operations_overview.py --config PATH_TO_CONFIG --state PATH_TO_APPROVAL_STATE --supervisor PATH_TO_STATUS_JSON --report PATH_TO_HOST_REPORT_JSON
python .\offline_payload_check.py --size 1536
```
Use only flags for files that exist. Saved host evidence is historical and unsigned, never authorization or release approval. Missing/invalid reports remain unverified. The overview uses installed tkinter and optional existing psutil; does not install them. Existing `live_dashboard.py` and `managed_server.py` remain independent.

## Approval required before implementation or activation of these security-sensitive changes
1. OAuth provider and real SDK network binding (v1/v2): a bug could permit incorrect identity/session access or token leakage. Proposed exact issuer/audience/expiry/PKCE/state/redirect checks and negative controlled tests, scoped credentials, separate staging, no public activation. Original `server.py`, `bridge_server.py`, `model_server.py` and actual reviewed dependency versions required; secrets excluded.
2. Remote Sampling, Elicitation, Tasks and subscriptions: reverse model requests, prompts, input requests, task mutations and notifications can reveal data, consume usage or execute work. Proposed explicit negotiated capabilities and per-request identity/scope checks, consent for sensitive input/action, no cross-user notification, no silent retry or arbitrary URL retrieval. Client capability cannot be forced; no paid model API fallback.
3. Interactive MCP Apps: HTML/JS execution, UI RPC and external resource requests may enable injection or data exfiltration. Proposed client-supported isolated rendering, strict CSP/sandbox, scoped RPC and no automatic external requests or privileged bridge. Existing resource-only forwarding remains unchanged.
4. Public Cloudflare/Tailscale activation and automatic failover: can expose the PC or an unauthenticated endpoint, change OAuth audience/issuer or route credentials to unintended origins. Proposed reviewed endpoints, stable domain/identity checks, loopback origin, verified authorization before exposure, no automatic public fallback or port forwarding. Private alternative is not equivalent to public ChatGPT access.
5. Live editor isolation: arbitrary Python in Blender runs with editor privileges; a weak sandbox risks files/credentials and overbroad containment risks projects/plugins. Proposed disposable test scene, separate low-privilege process/account or OS sandbox, explicit input/output permissions, no host secret sharing. No change to live Blender/Unity/Unreal execution before review. Actual Windows testing required.
6. Integrated graphical start/stop and recovery controls: can launch executable code or interrupt active work if configuration or ownership checks are wrong. Proposed reuse of reviewed controller, owned process handles only, explicit local confirmation, never attach to existing server, no remote admin API. Existing controller unchanged.

The above are approval proposals, not features implemented by V31. Even approval does not establish real host compatibility. Remaining ordinary performance tests and installer packaging must follow verified integration. Do not expose V1 or candidate publicly on the basis of offline tests.
