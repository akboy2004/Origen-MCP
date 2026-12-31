# 0.14.0 — Transparent bidirectional MCP bridge

- Preserve full tool descriptions, titles, output schemas and non-policy annotations.
- Keep original metadata for local review; bind newly exposed fields to full-definition fingerprints while retaining legacy pins for simple tools.
- Preserve approved upstream arguments, mixed content and result metadata in direct and smart modes (semantic JSON).
- Preserve structured JSON-RPC errors over both transports without treating a valid application error as a broken connection.
- Forward bounded progress text with original content and remapped progress tokens; keep dashboard numeric-only.
- Explicitly reject oversized results without silent truncation; bound downstream stdio envelopes.
- 11 additional tests for fidelity and review, plus update of the previous intentional progress-stripping expectation.
- No claim of real ChatGPT, Unity or Blender verification, complete wire transparency, or unlimited context.
