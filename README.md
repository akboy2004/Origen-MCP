# Origen MCP · One hub for ChatGPT and AI agents

[Live website](https://origen-mcp.onrender.com/) · [English setup guide](https://origen-mcp.onrender.com/connect.html) · [Download V64](https://origen-mcp.onrender.com/download/Origen_MCP_V64.zip) · [GitHub release](https://github.com/akboy2004/Origen-MCP/releases/tag/v64.0.0-preview.3) · [License](LICENSE)

Origen lets a compatible AI client request work from the MCP servers connected to your PC. Codex is optional. Start with manual chat if you have no API key or remote MCP access.

## First run

1. Install Node.js 24 LTS. Verify the [ZIP checksum](docs/download/SHA256SUMS.txt), extract the archive and open a terminal in `Origen_V64`.
2. Double-click **ADD_MCP.cmd** on Windows or run `.\ORIGEN.cmd mcp`. Paste an MCP URL, command, single-server JSON or supported GitHub link at `origen >`. Check the details and type **CONNECT**. All compatible tools become available. Press Enter at the confirmation to cancel.
3. Paste more setups in the same terminal. Use `/mcp` for saved servers, `/tools render` to search, `/remove design` to disconnect a named server or `/help` for examples. Type `/quit` to exit.
4. Start your usual client or run `.\ORIGEN.cmd chat` for manual web chat. Open the private helper link on this PC. Copy the prepared prompt to your preferred chat and paste its JSON reply back. Review each action and result in Studio. After a restart, start any external HTTP services and reopen your client under the same OS account.

**Upgrading V64?** Finish pending work and close Studio and your clients. Extract the new ZIP into a fresh folder. Open ADD_MCP.cmd there and confirm with **UPGRADE** when prompted. The updater backs up the old Core and keeps your saved servers. [Connection guide and commands](https://origen-mcp.onrender.com/connect.html#hub).

On Linux use `node origen.mjs mcp` and `node origen.mjs chat`. For direct ChatGPT, Claude Desktop, provider APIs, other clients and editor setup, see [the interactive connection guide](https://origen-mcp.onrender.com/connect.html#chatgpt) or the [desktop guide](Origen_V64/CHATGPT.md). A public repository URL alone cannot serve as a remote MCP endpoint.

## Non-commercial use

The original Origen work is source-available under the [Origen MCP Non-Commercial License 1.0](LICENSE). Cloning, study, non-commercial changes and competition evaluation are permitted. Commercial use requires separate written permission. The [nested MIT gateway](Origen_V64/Core/origen-mcp/LICENSE) and [separately licensed site assets](docs/assets/NOTICE.txt) keep their own licenses.

## Connection guides


[Connect a GitHub MCP from chat](Origen_V64/GITHUB_CONNECT.md) · Send a public repository link and your task. Check the package in local Studio before installing. Includes upgrade steps for V64 Continue.

- [Connect ChatGPT, Claude Desktop or a provider API](Origen_V64/START_CHAT.md)
- [Install a supported MCP from a GitHub link](Origen_V64/GITHUB_CONNECT.md)
- [Connect a local program or remote server](Origen_V64/CHATGPT.md)
- [Set up Blender, Unity or Unreal](Origen_V64/STUDIO_GUIDE.md)
- [Continue a project](Origen_V64/SESSION.md) · [Transit walkthrough](Origen_V64/PROJECT_GUIDE.md) · [Release notes](Origen_V64/V64_NOTES.md)

![Native Blender render of the 27-part Transit scene](docs/assets/transit.png)

The image shows the output of the local V64 adapter, with a presentation camera, floor and lights added by the test script. A synthetic MCP client submitted the same plan the site exports. Local decisions in this test were scripted.

## What changed in V64

- The general MCP Hub adds automatic catalog discovery, server aliases, schema checks and reviewed requests. Its two routing operations are part of the 26 base desktop tools.
- ChatGPT Studio restores a private connection and supports an optional reviewed project checkpoint. Direct use requires an eligible account and either the official tunnel with runtime credentials or a private OAuth service. A manual JSON flow is available without an API key.
- Model sessions support local or explicitly authorized cloud drafts. New editor features include grids, rings, editable facial keys on duplicate meshes and experimental Unreal Identity steps.

- [Project memory](Origen_V64/PROJECTS.md) lets an operator hand reviewed tasks between two local MCP clients, revoke access and restore saved notes. Optional local model fallback can prepare new Blender proposals.
- [Setup and updates](Origen_V64/UPDATE.md) cover Windows setup, maintenance and verified ZIP or signed feed updates.
- [Character workflows](Origen_V64/CHARACTER.md) include a Blender preview rig, experimental Unreal tracking and optional template fitting.
- [Test boundaries](Origen_V64/V64_NOTES.md) distinguish local checks, simulated providers and native editor validation.

## Run the application

1. Download the linked ZIP. Check the checksum against a trusted copy, extract the entire folder and use a private test account with Node.js 24 LTS. Read the guides before connecting. Windows users can run CHECK.cmd. Linux users can run `node Core/launch61.mjs check` inside Origen_V64. This runs the local diagnostics without requiring an AI account.
2. Run HUB.cmd or `node Core/launch61.mjs hub`. Paste a setup at the first prompt, or enter **A** to specify a name and configure the server manually. Check the publisher and type **CONNECT**. All compatible tools are available automatically. No per-tool choices are needed.
3. For ChatGPT follow [the setup guide](Origen_V64/CHATGPT.md) once, then use CHATGPT.cmd or `node Core/launch61.mjs chatgpt`. Ask for `origen_find_tools` and the connected server counts. The SDK test uses a substitute client. Live ChatGPT account access remains unverified.
4. Other local agents can use OPTIONS.cmd → 6 or `node Core/launch61.mjs export`. Merge the generated snippet, restart the MCP client and open one Studio window to review calls.
5. Optional Codex registration. Close Codex. Use CONNECT.cmd on Windows or `node Core/launch61.mjs quick` on Linux. Inspect the proposed configuration, confirm with Y and restart Codex. Ask Codex to call `origen_ping` and `origen_connection_health` on `origen-v64`. Confirm desktop revision 64.

Editor setup is separate. Follow the [Transit walkthrough](Origen_V64/PROJECT_GUIDE.md) on an empty scene. Only the local operator should have access to the Studio link. Keep credentials, session links, private ticket values and user files out of chat. A paired external tool may dispatch immediately when the operator approves it.

## Explore the website

Serve the static folder with `python3 -m http.server 3000 --bind 127.0.0.1 --directory docs` and open http://127.0.0.1:3000/. No build, API key or CDN is required.

- Open Docs → Step-by-step connection guide for Windows and Linux commands, English instructions, and tailored Blender, Unity and Unreal requests.
- Rotate or collapse the client / MCP / editor assembly. Light and dark modes, keyboard operation and reduced motion are supported.
- In Workflow, choose one to five gates and a strip color. Review the parts and get a Blender request for the real MCP tool, or download the editable glTF file. The website holds no local approval authority.
- All three software links point to the same full V64 ZIP. The web preview has no access to a local installation or a running game project.

## Source and validation

| Path | Purpose |
| --- | --- |
| Origen_V64/Core/hub64.mjs | Shared catalog and approved tool dispatch |
| Origen_V64/Core/chatgpt64.mjs | Private tunnel stdio entry point |
| Origen_V64/Core/desktop64.mjs | Local MCP desktop entry point |
| Origen_V64/Core/studio61.mjs | V64 queue, review decisions and result collection |
| Origen_V64/Core/editors | Blender, Unity, Unreal Engine and MetaHuman adapters and fixtures |
| docs | Static site, local assets and full release download |
| tests | Browser, SDK and native editor acceptance checks |
| tools/package.py | Full ZIP creation, manifests, extraction checks and hash |

Use a clean checkout. No change to installed profiles is required for these checks.

```sh
# Linux with Node 24 and Blender 4.3.2 on PATH
node tests/full.mjs
# Optional Python 3.12 with mcp 1.29.0
python3 tests/client.py
# Optional Playwright and Chromium. Set CHROMIUM to the local executable if necessary.
python3 tests/browser.py
python3 tests/guide.py
python3 -B tests/handoff.py
# Requires pexpect, the MCP SDK, Blender and Playwright
python3 -B tests/chatgpt.py
python3 -B tests/update.py
python3 -B tests/character.py
# Regenerate the archive with Python 3.12 from this verified source tree
python3 tools/package.py
# Further tests from the application root
cd Origen_V64/Core
node --test --test-concurrency=1 checks*.test.mjs ui61.test.mjs
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python editors/blender_batch62.py
```

The native fixture stages the application and Studio in a temporary directory, checks all 15 browser configurations and exercises an approved job in a clean Blender background process. It checks the separate glTF import too. Add `--render` to the full test to regenerate the included Blender render. The fixture uses scripted approvals on a fresh queue. It does not sign into an AI provider.

## Preview limits

- Linux desktop and Blender tests ran in an isolated environment. No Windows native acceptance is claimed. The optional Windows launcher is unsigned. Keep OS protections enabled.
- Unity compilation, Unreal Engine execution, MetaHuman workflows on actual characters, third-party servers and live provider authentication still need native verification. See [V64 notes](Origen_V64/V64_NOTES.md) for results and limitations.
- The application is based on a pre-existing V62 archive with earlier AI assistance. V64 changes the desktop app, adapters, Studio and installer. Published hosting of docs will make the full application available to visitors.
- The nested gateway has its own [MIT license](Origen_V64/Core/origen-mcp/LICENSE) and [notices](Origen_V64/Core/origen-mcp/THIRD_PARTY_NOTICES.md). The [non-commercial license](LICENSE) applies to the original Origen code and documentation. See [site credits](docs/assets/NOTICE.txt). Third-party marks identify integrations. No endorsement is implied.
- Development used AI assistance, including Codex. A passing fixture does not establish live AI model or production acceptance.

## Windows packaging

NSIS 3.11 can build the separate optional per-user setup from the same ZIP. From the tools directory, pass the trusted archive digest and an absolute output path to makensis as SHA and DEST defines. The installer embeds the same ZIP that the website serves. No signing key or automatic publication is included. Use the manual Windows review workflow on a disposable runner to check the host setup. A hosted Windows Server runner cannot replace hands-on Windows 10 and 11 testing.

For a reviewed source change, refresh the Core manifest deliberately with `python3 tools/package.py --refresh-core`, compare the new inventory with the change list and rerun the release tests. A normal `python3 tools/package.py` checks the existing inventory and refuses drift.
