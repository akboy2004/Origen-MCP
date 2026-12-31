# Execution tracking and recovery (0.17.0)

The gateway can record opt-in metadata receipts for direct upstream MCP tool calls, including calls routed via Smart Mode. It never rewrites the upstream tool result, stores command arguments or stores output. It does not execute a previous call when restarting.

## Enable on your local PC

Bind a Unity project if not already bound. Keep the gateway config and backups outside that project. Close the gateway before changing its configuration, then run from the source directory:

```powershell
node src/cli.mjs journal-mode on --reviewed
node src/cli.mjs journal-list
```

Restart your MCP client. If using a custom config path, add `--config PATH` to each command. This setting is disabled by default and cleared when rebinding or unbinding a project. It records metadata outside the project, even for read-only project bindings; it does not grant extra tool privileges. Existing receipts are retained when the setting is disabled.

## Use from a compatible AI host

- `origen_operation_list`: page through recent receipts (limit 1–50, offset 0–1000).
- `origen_operation_read`: read a receipt by ID.
- Use the existing checkpoint tools for assistant task notes. These notes are not verified results.
- After a disconnected or interrupted operation, inspect the real Unity scene, Blender object, or affected file before deciding whether to repeat a command. Re-run preflight and obtain any required approvals for a new call. Do not automatically replay old operations.

Local inspection also works with recording turned off: `node src/cli.mjs journal-read ID` and `node src/cli.mjs journal-list OFFSET` (while the project remains bound).

## State meanings

| State | Meaning |
|---|---|
| pending-or-interrupted | Start receipt written, no readable completion recorded. Could still be running, not sent, or already applied. |
| result-returned | Gateway accepted the upstream non-error result, not evidence of host delivery or successful scene changes. |
| tool-error / rpc-error | Upstream returned an error. Side effects are still possible. |
| outcome-unknown | Transport, cancellation or configuration interruption; inspect actual project. |
| result-withheld | Result failed validation or size bounds; no partial upstream payload is forwarded. |
| not-dispatched | Gateway stopped after writing a start receipt but before calling the upstream transport. |

Start and end files are written separately with exclusive creation and file sync. They contain receipt ID, project binding, time, server, gateway route, mode and schema fingerprint (start), and time and status (end). No arguments or result bodies. Storage is bounded to 1,000 start records per project binding and 10,000 scanned directory entries. Stop clients and archive receipts locally when necessary; no automatic deletion or replay. The capacity limit is not a cross-process transactional quota. A start-write failure blocks dispatch. A completion-write failure leaves an incomplete or unreadable receipt and records a metadata-only warning; it does not replace the original MCP output. Malformed receipts are explicitly reported as partial inventory. Receipts are not tamper-proof and are not durable proof of host delivery, engine state, or power-loss atomicity. Local OS access and sandbox restrictions remain unchanged.

Scope: upstream MCP tool calls only. Built-in project file edits, approved local command recipes, and assistant checkpoint saves are not journaled by this module; their existing audit and backup controls remain. Real ChatGPT Desktop, Unity and Blender compatibility remains unverified. No new AI API or automatic execution loop is introduced.
