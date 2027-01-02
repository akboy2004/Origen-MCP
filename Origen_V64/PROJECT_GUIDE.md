# Origen MCP V64 · Transit walkthrough

This package contains the full Origen MCP V64 application. The project includes the updated Core and all launchers. The two historical planning prompts have been replaced by this guide and a sample plan. Use the checksum for this package. It differs from the earlier private archive.

## First connection

1. Read [START_HERE.md](START_HERE.md) and [V64_NOTES.md](V64_NOTES.md). Verify the archive digest against a trusted source. Extract the whole folder to a disposable local account. Use a trusted, patched Node.js 24 LTS runtime. For Windows, run CHECK.cmd first. For Linux, run `node Core/launch61.mjs check`. The optional Windows executable is unsigned and Windows acceptance is still pending. Keep operating system protections enabled.
2. For ChatGPT follow [the private connection guide](CHATGPT.md). For optional Codex registration, close Codex and open CONNECT.cmd on Windows or run `node Core/launch61.mjs quick` on Linux. Inspect the proposed configuration and confirm with Y. Reopen Codex and ask it to call `origen_ping` and `origen_connection_health` on `origen-v64`. Check for desktop revision 64. The default profile has 26 tools. Editor setup is separate.

## Make an editable transit gate

1. Use a disposable Blender scene, Object Mode, unit scale 1.0. Close other Blender instances. Read [the Blender guide](Core/BLENDER62.md). Load Core/editors/blender61.py as an external Text Editor script and run it once. Keep link61.py beside it.
2. Keep ChatGPT Studio open if it is already running. Otherwise run STUDIO.cmd on Windows or `node Core/launch61.mjs studio` on Linux. Use its private link only in the same machine's browser. Keep it out of chat and screenshots.
3. Give the client [Transit-Plan.json](Transit-Plan.json) as data and ask it to call `origen_scene_request` with the JSON object as the arguments. Keep the returned ticket private. For another layout, use a JSON plan from the website.
4. Review the exact scene and steps in Studio. The included example expands 11 box operations into 27 named parts and then inspects Deck. It uses three gates 1,800 mm apart. Check the active scene, approve and use F3 → Origen Apply Reviewed Job within 120 seconds. Confirm the correct job.
5. Inspect the scene and the metrics. Expected overall bounds in Blender are 4,700 × 5,600 × 3,440 mm. The inspected deck alone is 180 mm tall. Use native Undo if necessary. Choose Share result only after inspection. One client collection is allowed. Inspect the actual scene after any interrupted action.

The website's glTF is an independent geometry export, with Y up. The V64 plan uses Blender Z up. The colored strips are box geometry. Material appearance can differ between renderers. The site cannot approve a local job.

Read [Studio setup](STUDIO_GUIDE.md), [editor status](Core/EDITORS62.md) and [migration and rollback](MIGRATION.md) before using other workflows. Keep the optional owner service and all real projects outside this walkthrough.
