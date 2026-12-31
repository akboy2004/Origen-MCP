# 0.9.0

- Bounded `allOf`, `anyOf`, `oneOf`, `not` input schema support, with full branch preflight, node budget, evaluation budget and fail-closed errors.
- Decimal `multipleOf` validation without an absolute floating-point epsilon acceptance window (parsed JS numbers only).
- Selected-server integration check: explicit review, enabled server required, only selected server starts, tool calls disabled, schema issue summary, protocol and connection status, configuration guarded and unchanged.
- Local release check runner: actual regression, manifest, stdio, HTTP, protocol matrix, synthetic stability and Linux isolation evidence; time and output limits; skipped vs failed reporting; external release gates remain unverified.
- Portable installer default directory now follows runtime version; Windows installer source and plugin manifest version bumped.
- New host verification runbook. Eleven additional automated tests cover composition, resource bounds, decimal accuracy and stdio/HTTP diagnostic behavior.

No official SDK migration, real ChatGPT/engine host verification, Windows compiler run, public publication or OS containment certification is claimed.
