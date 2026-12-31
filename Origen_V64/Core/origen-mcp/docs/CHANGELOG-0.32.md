# 0.32.0

- Add explicit `remote-proof` command for short-lived synthetic HTTP verification, backed by the existing pinned downstream fixture and receipt verifier.
- Add an allowlisted loopback listener, private authenticated internal transport, hidden challenge, body/concurrency/total request and expiry controls.
- Add `remote-proof-check-url` for non-consuming endpoint verification, and a fixed-URL Sites proof adapter example.
- Preserve existing local and bearer-authenticated HTTP gateway behavior. No real engine/project access, public deployment, production remote authentication or ChatGPT host permissions are claimed.
