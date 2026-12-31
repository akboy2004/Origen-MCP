# v5 — independent tool semantics and host release evidence

Base: exact v4 archive. Existing four tool registrations and output fidelity logic preserved. No modifications to the running Windows gateway or unsaved Blender state.

- `tool_policy.py` adds independent per-tool argument restrictions before admission, schema validation, or process creation. JSON Schema is not an authorization mechanism. In particular, addon update flags, arbitrary image inputs, unexpected scene roots, user-prompt forwarding, and unapproved asset providers are denied. Existing documented public wrapper options are preserved, with control characters and extreme frame values rejected. The frame range is a conservative safety choice; change only after a reviewed Blender version-specific check.
- `release_check.py` collects hashes and presence of expected source and dependency manifest files and versions of core packages without importing gateway modules or reading .env. `--audit-dependencies` explicitly runs the installed pip-audit in the current environment; it does not install it. It requires network access to vulnerability data and should be run inside the actual gateway environment. No clean bill of health is asserted for missing/skipped/failed audits. No automatic approval or deployment.
- Regression tests are synthetic except for local loopback HTTP fixtures and validator subprocesses. No FastMCP SDK, actual OAuth source, or Windows environment available here. Original v4 limitations remain. No full transport-level memory cap or protection for separate existing modeling/execute-code tool is claimed.

## Local commands (after copying additive patch to a backup/staging directory)

Use the same interpreter and dependencies as the existing gateway:

    python -m unittest discover -v
    python release_check.py --root .
    python release_check.py --root . --audit-dependencies

The release checker deliberately exits 2 because manual release gates are not automatically cleared. Keep the server private until actual token and session checks, dependency audit, Windows process isolation, and real SDK/host parity tests pass. Existing source and lockfiles should be shared without secrets if assistance is needed; a hash report alone cannot replace source review.

References: MCP authorization/security considerations (https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization); FastMCP tool documentation (https://github.com/PrefectHQ/fastmcp/blob/main/docs/servers/tools.mdx).
