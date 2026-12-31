# Transparent MCP passthrough (0.14.0)

Use direct discovery for personal Unity/Blender work: `node src/cli.mjs mode direct`. Restart connected clients. Direct is already the default when no mode is set. Smart discovery remains optional; both modes forward the same approved tool results.

## Fidelity contract

For an approved upstream tool, the gateway routes its original name and validated argument JSON values, without an intermediate model, summarization, code rewriting or image re-encoding. It preserves the full description, title, input and output schemas and supported annotations. Result `content` blocks (including images, audio and embedded resources), `structuredContent`, `isError` and result metadata are returned without rewriting. Upstream JSON-RPC errors retain their code, message and data and are correlated with the host's request ID. Local gateway errors remain distinguishable from upstream protocol errors. Valid progress messages now retain text up to 4096 bytes; larger messages get an explicit withholding notice. Numeric validation, the 100-event cap and token remapping remain in place.

Exceptions: the gateway namespaces tool names to avoid collisions, changes safety annotations conservatively to reflect local policy, and does not advertise unsupported execution/UI/icon metadata. The complete original tool definition is available for local dashboard review. Transport envelopes, IDs and progress tokens are reconstructed. Request `_meta` other than mapped progress is not relayed. This is semantic JSON preservation, not byte-for-byte serialization or arbitrary precision beyond JS JSON numbers. Output-schema metadata is forwarded, not executed or independently validated against all JSON Schema semantics. Hosts may interpret or omit result metadata, images or errors; this must be tested in the real host. No automatic replay of failed write calls.

The original approval and schema checks apply. Legacy fingerprints remain valid for tools with only the original four definition fields. Any tool with additional metadata now needs a full-definition fingerprint; older pins for such tools fail closed. Review the full metadata and pin again via the authenticated dashboard or local `discover`/`policy` commands. A metadata change will require renewed review, not silent approval.

Result budgets are still bounded (maximum wire message 2 MiB, smaller configurable per-server limit, reserve for downstream envelopes). Oversized results are withheld with an error, not silently summarized or partially returned. Transport-level overflows/disconnects may prevent receipt and leave action outcome unknown. For larger scene data request narrower tool queries or supported pages; there is no generic large-artifact store in this release. Progress is subject to validation and caps. Local command recipes still have separate output limits and UTF-8 capture; they are not arbitrary shell passthrough.

Approved upstream content, including descriptions, errors and progress, is untrusted data. It may contain secrets or instructions. Only connect reviewed tools and datasets that may be sent to your AI host; automatic secret redaction is not provided. Never forward passwords/tokens or allow tool output to authorize further actions. No raw tool results are persisted in gateway audit logs. OS-level containment is still incomplete. ChatGPT usage/context limits and product permissions still apply.

## Tests

`node --test tests/release14.test.mjs` uses synthetic MCP servers to assert deep equality of code, Unicode, whitespace, image base64, resource blocks, structured JSON and error data over stdio and HTTP SSE, plus metadata pin review and size-limit handling. No Unity, Blender, or ChatGPT host is simulated as a verified real integration.
