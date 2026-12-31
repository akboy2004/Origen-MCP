# V0.12.0 — Personal Unity workspace foundation

- Explicit local Unity-project binding and revocation; no default access or proof-config access.
- Four read-only project tools and one optional write tool exposed in both gateway modes.
- Bounded path listing and filename search; approved UTF-8 source reading with content hash.
- Relative-path scope, directory identity checks, symlink/junction/hardlink and unsafe path restrictions.
- Local one-time approvals for full-text edits, SHA-256 preconditions, cancellation/config checks and independent recovery records.
- Per-binding write lock, exclusive new-file creation, temporary-file replacement, local CLI-only guarded restore; no automated deletion.
- Dashboard workspace indicator and authenticated approval integration; configuration restore/profile strips local project binding.
- Synthetic end-to-end stdio test combining project access and a separate MCP server. No real Unity Editor or ChatGPT host verified.
- No generic terminal or arbitrary executable tool; existing reviewed upstream server mechanisms retained. No OS sandbox guarantee.
