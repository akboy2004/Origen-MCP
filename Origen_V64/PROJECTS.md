# Project handoff in V64

Each local stdio client starts its own desktop process on the same computer. One process may hold one active project grant and each project has one current recipient. Do not pool multiple people's sessions through a shared server. Display names are self-reported. The random code in a client must match the private Studio card.

## Try a handoff

1. Open the desktop client and STUDIO.cmd. On Linux use `node Core/launch61.mjs studio`. Sign into each client independently. Add another local client through OPTIONS → 6 if needed. Gemini, Cursor, Claude, VS Code, generic MCP and Codex each have a snippet. Exporting configuration does not authenticate an account.
2. Client A calls `origen_project_open` with the first JSON object. Compare its code in Studio and choose **Allow for 30 minutes**. Use `origen_project_read` with the second object. A new project starts at revision 0. A request waiting on review reports pending. A read can wait up to 20 seconds.

```json
{"project":"transit","client":"Client A"}
```

```json
{"project":"transit","waitSeconds":15}
```

3. Ask A to call `origen_project_save` for a practice project. Supply the actual current revision and replace all four fields every time. Inspect the diff between the previous and proposed notes. Select **Save reviewed notes**. The first pending item becomes the next task.

```json
{"project":"transit","revision":0,"summary":"Plan a Blender station","completed":[],"pending":["Build three gates with orange lights","Measure clearance"],"decisions":["Start in an empty scene"]}
```

4. On client B call `origen_project_open` with the same project and client name Client B. Compare its code separately and inspect all notes it will see. Approval ends A's access and discards outstanding proposals for that project. Call `origen_project_read` in B. Read back the next step and check user intent before submitting any new change. No authority, external login, chat history or running editor command is transferred.
5. Use `origen_project_history` for recent counts and timestamps from the start of the current grant. Use `origen_project_close` to release it. Both take only the project field. Reopen after a client restart. Studio **Revoke** ends access. Global pause cancels outstanding access and review requests. Already shared content and in-flight edits cannot be recalled.

## Local planning and history

Run PROJECTS.cmd or `node Core/launch61.mjs projects` from the extracted V64 folder. Pick a saved project. R shows local history. RESTORE creates a new revision, invalidates pending decisions and ends current access. F and the exact project slug remove the notes. Neither changes the scene. Superseded revisions are limited to 16 total per project. Notes older than 30 days are cleaned during later project activity when the project has no open grant or review. Up to 32 saved projects share the private Studio SQLite store. Backups and retired folders can retain older copies.

P lists local Ollama and LM Studio model names. Use your own trusted offline models on their default loopback ports 11434 and 1234. Services may independently forward data. Choose one or two model numbers, separated by a comma. PLAN sends the displayed snapshot to the first model. A second chosen model is used only for refused connections or HTTP 502, 503 or 504. No automatic switch follows an authentication failure, rate limit, timeout or invalid plan.

A valid draft is limited to a new Blender layout with primitives, lights and cameras. QUEUE creates a pending Studio job. Inspect before approving, apply in a disposable scene and share metrics. S in the planning terminal checks status and collects a released result once. Keep the terminal open. No automatic edit, replay or completion claim is made. Use the active client to update tasks after verifying the actual result.

## Privacy

Treat notes as untrusted, plain-language context. Never include private files, contact data, credentials or tickets. The text filter catches common formats only. No per-user encryption is supplied by the project store. Protect your operating-system account and disk. Use separate OS accounts for untrusted users. Client B may send released notes to its own provider. A new grant always needs your own local decision.
