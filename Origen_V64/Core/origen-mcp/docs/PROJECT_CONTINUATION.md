# Project intelligence, checkpoints and visual feedback (0.15)

The AI host remains the planner. Origen performs approved calls; it does not use an intermediate model, rewrite upstream tool results, or automatically execute checkpoint notes. Existing direct and smart routing keep their 0.14 passthrough behavior. MCP protocol envelopes, namespacing, policy overrides and safety limits still apply.

## Start with a disposable Unity project

1. Extract the source. Install a supported Node.js 22+ runtime. Run `npm test` and `node src/cli.mjs probe`.
2. Follow `HOST_VERIFICATION.md` to test the intended desktop host with the isolated proof kit. A local probe is not proof of ChatGPT connectivity.
3. From PowerShell, use a separate local config and bind a disposable copy of your Unity project:

```powershell
$cfg = "$HOME\.origen-mcp\game-dev.json"
node src/cli.mjs init --config $cfg
node src/cli.mjs project-bind "D:\unity projects\india openworld game - test copy" read --reviewed --config $cfg
node src/cli.mjs client-config codex --config $cfg
```

The example test-copy path must actually exist. For a supported ChatGPT desktop local plugin, follow the host's supported registration instructions and add `--config` and the absolute configuration path as separate arguments to the copied plugin's `mcp.json`. Do not reuse the isolated proof config for project access. Do not publish this configuration or expose its local approval endpoint. Stop sessions before changing configuration. See `UNITY_LOCAL_AGENT.md`, `HOST_VERIFICATION.md`, and `CONTROLLED_EXECUTION.md` for further setup.

4. After reviewing already installed Unity and Blender MCP server launch settings, configure them using the integration recipes. Use `integration-check SERVER_ID --reviewed --config $cfg` to inspect each selected server's compatibility. Review and pin individual tools before use. Start with read-only calls to identify the active project/scene; the gateway does not guarantee upstream engines target the bound project.

## New tools

| Tool | Behavior |
|---|---|
| `origen_source_inventory` | Live bounded source-file inventory, no cached stale index. |
| `origen_source_search` | Literal source-line search, exact text, path, line and SHA-256. |
| `origen_project_image` | Explicitly named PNG under Assets, unchanged original bytes plus hash and dimensions. |
| `origen_checkpoint_list` | Saved checkpoint IDs in the private backup directory. |
| `origen_checkpoint_read` | Original saved assistant notes, marked unverified and untrusted. |
| `origen_checkpoint_save` | Save a new immutable note only in write-enabled workspace and after local approval. |

Search uses a bounded 2,000-entry scan, per-file read limit of 128 KiB, approximately 8 MiB total read budget, explicit partial results, and literal case-sensitive or case-insensitive comparison. Matching lines longer than 8 KiB are counted as omitted, not silently shortened. It is not a C# compiler or semantic symbol graph. Read an exact file with `origen_project_read` before editing it. Existing writes still require the expected SHA-256 and approval.

The image tool validates the PNG signature, IHDR length, dimensions and IEND marker; it does not decode the complete image or independently prove that the file is a genuine screenshot. Maximum 1 MiB, dimensions up to 4096×4096. No capture, resize, recompression or automatic reading of other image files. Upstream MCP image content is separately preserved by the existing passthrough path within its wire limits. The host determines how images are presented to the model.

Checkpoint notes are stored outside the project in its private backup directory, not uploaded by the gateway. They are not authoritative execution receipts, and may include untrusted text. Do not store secrets or sensitive project data unnecessarily. Limits: 100 records per binding, 12,000 characters of notes, 24 KiB review payload; bounded inventory. The local owner can review and manage the private directory. No automatic note deletion or replay. A new project binding creates a new backup directory, so keep the existing binding for continuity.

## Example host workflow

Ask the connected AI to inspect the approved Unity scene and current project files, identify the smallest proposed change, request approvals for edits and engine operations, then inspect the original compilation errors or screenshots. Save a checkpoint only if requested; on a later turn, read it and verify current project state before taking action. If an operation times out or disconnects, inspect state first rather than blindly rerunning it. The gateway does not contain an autonomous planner or claim to implement the MCP Tasks extension.

## Verified vs pending

The Node test suite uses temporary Unity-layout projects and independent synthetic engine-like MCP servers. It verifies literal search, unchanged PNG bytes, checkpoint persistence and approvals, and exact code routing across two processes. It does not prove real Unity, Blender, ChatGPT Desktop, Windows installation or OS sandbox compatibility. Those require a supported host and actual installed applications.
