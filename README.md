# Origen MCP · Local MCP gateway for AI agents

**Connect your MCP servers once.** Origen gives ChatGPT, Claude Desktop and other compatible clients a shared catalog of tools on your PC. Search across servers, review each proposed action in Studio and decide which results to share.

[**Download V64**](https://origen-mcp.onrender.com/download/Origen_MCP_V64.zip) · [Website](https://origen-mcp.onrender.com/) · [Setup guide](https://origen-mcp.onrender.com/connect.html) · [Terminal commands](https://origen-mcp.onrender.com/mcp-commands.html) · [Release notes](https://github.com/akboy2004/Origen-MCP/releases/latest)

[![Origen MCP connects AI clients to local tools through one gateway](docs/assets/origen-mcp.png)](https://origen-mcp.onrender.com/)

## Connect your first MCP server

Install [Node.js 24 LTS](https://nodejs.org/en/download). Verify the [full desktop ZIP](https://origen-mcp.onrender.com/download/Origen_MCP_V64.zip) against the [SHA-256 checksum](docs/download/SHA256SUMS.txt). Extract it to a new folder and open `Origen_V64`.

**Windows** · Double-click `ADD_MCP.cmd` or run this in Command Prompt or PowerShell.

```powershell
.\ORIGEN.cmd mcp
```

**Linux** · Start the same console from Terminal.

```sh
node origen.mjs mcp
```

At `origen >` paste one trusted **Streamable HTTP URL**, local **stdio command**, single-server JSON configuration or [supported GitHub repository](Origen_V64/GITHUB_CONNECT.md). Verify the publisher, address and arguments. Type `CONNECT` to approve or press Enter to cancel. Discovery can download and run third-party code on your PC. Keep secrets out of pasted text.

| Inside Origen | What happens |
| --- | --- |
| `/mcp` | Show saved servers and compatible tool counts |
| `/add` | Add another server without leaving the terminal |
| `/tools render` | Search all connected servers for rendering tools |
| `/remove design` | Review disconnection of the server named design |
| `/help` or `/quit` | See examples or exit with connections saved |

Origen discovers all compatible tools automatically. The catalog stays under your OS account after a restart. Start any external HTTP services you use before requesting work.

**Upgrading V64?** Close Studio and all clients first. Open `ADD_MCP.cmd` in the new folder. If prompted, type `UPGRADE` to back up the previous Core and retain your servers.

## Connect an AI client

| Client | How to use Origen |
| --- | --- |
| [ChatGPT, Claude or Gemini in a browser](https://origen-mcp.onrender.com/connect.html#paste) | Run `.\ORIGEN.cmd chat`, open the private link on this PC and exchange the prompt and JSON reply manually. No API key or tunnel is needed. |
| [Direct ChatGPT MCP](https://origen-mcp.onrender.com/connect.html#direct) | Use an eligible workspace and a configured private tunnel or an authenticated owner service. |
| [Claude Desktop](https://origen-mcp.onrender.com/connect.html#claude) | Run `.\ORIGEN.cmd claude`, review the local configuration and restart the client. |
| [Other local MCP clients](https://origen-mcp.onrender.com/connect.html#clients) | Run `.\ORIGEN.cmd export`, merge the appropriate settings and open `.\ORIGEN.cmd studio` for review. |
| [Cloud APIs](https://origen-mcp.onrender.com/connect.html#api) | Use `.\ORIGEN.cmd ai` with a supported provider and your own API key. Provider charges and limits apply. |

On Linux replace `.\ORIGEN.cmd` with `node origen.mjs`. For optional Codex registration, follow the [desktop client guide](https://origen-mcp.onrender.com/connect.html#codex). To move a task between clients, [share a reviewed project checkpoint](Origen_V64/SESSION.md).

## How the MCP gateway works

Origen uses the Model Context Protocol (MCP) to route tool requests. Its catalog supports up to 50 servers and 1,500 tools per server within schema and size limits. Each server has its own name, so two tools can share a name without sharing a route.

1. Ask your client to use `origen_find_tools` to find a tool for your task.
2. The client can propose a call with `origen_request_tool`. Inspect the server, tool and arguments in Studio before you approve. Approval can run the action immediately.
3. Check the result before sharing. The client can collect the released result once. Finish or cancel the current request before starting the next one.

Read the [transport and credential guide](Origen_V64/CHATGPT.md) for the supported configurations. Downstream interactive OAuth and legacy SSE need a separate compatible connector. Keep private Studio links and credentials out of chat.

## Try a Blender workflow

[Explore the 3D workflow](https://origen-mcp.onrender.com/#workflow) and export a glTF scene or a plan for local review. The [Transit walkthrough](Origen_V64/PROJECT_GUIDE.md) covers the Blender adapter. [Unity and Unreal Engine support](Origen_V64/STUDIO_GUIDE.md) is experimental.

![Transit scene with three gates composed of 27 editable Blender objects](docs/assets/transit.png)

The Blender test used scripted approvals. It added a presentation camera, lights and floor to the 27 objects in the example plan.

## More guides

- [Install a supported MCP from a GitHub link](Origen_V64/GITHUB_CONNECT.md) and inspect the package before approval.
- [Start a chat](Origen_V64/START_CHAT.md) or [transfer a project between clients](Origen_V64/PROJECTS.md).
- [Set up character workflows](Origen_V64/CHARACTER.md) for Blender and experimental Unreal tracking.
- [Install and update V64](Origen_V64/UPDATE.md). Run `CHECK.cmd` on Windows or `node Core/launch61.mjs check` on Linux for local diagnostics.

## Non-commercial license

The [Origen MCP Non-Commercial License 1.0](LICENSE) permits cloning, study, non-commercial changes and competition evaluation. Commercial use of the original Origen work requires separate written permission.

## Explore the website

Serve the static folder with `python3 -m http.server 3000 --bind 127.0.0.1 --directory docs` and open http://127.0.0.1:3000/. No build, API key or CDN is required.

- The [terminal command reference](https://origen-mcp.onrender.com/mcp-commands.html) includes a local command builder, search examples and troubleshooting. The [setup guide](https://origen-mcp.onrender.com/connect.html) covers Windows and Linux installation, client connections and editor requests.
- Rotate or collapse the client / MCP / editor assembly. Light and dark modes, keyboard operation and reduced motion are supported.
- In Workflow, choose one to five gates and a strip color. Review the parts and get a Blender request for the real MCP tool, or download the editable glTF file. The website holds no local approval authority.
- All three software links point to the same full V64 ZIP. The interactive workflow has no access to a local installation or a running game project.

## Source and validation

| Path | Purpose |
| --- | --- |
| Origen_V64/Core/terminal64.mjs | Interactive MCP terminal and slash commands |
| Origen_V64/Core/hub64.mjs | Shared catalog and approved tool dispatch |
| Origen_V64/Core/chatgpt64.mjs | Private tunnel stdio entry point |
| Origen_V64/Core/desktop64.mjs | Local MCP desktop entry point |
| Origen_V64/Core/studio61.mjs | V64 queue, review decisions and result collection |
| Origen_V64/Core/editors | Blender, Unity, Unreal Engine and MetaHuman adapters and fixtures |
| docs | Static site, local assets and full release download |
| tests | Browser, SDK and native editor acceptance checks |
| tools/share_cards.py | Rebuild the three social previews from the website with Playwright and Chromium |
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
python3 -B tests/discovery.py
# Terminal setup in a temporary profile with pexpect
python3 -B tests/terminal_mcp.py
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

## Compatibility and known limitations

- [Windows Server checks](https://github.com/akboy2004/Origen-MCP/actions/runs/53264270974) covered a temporary installation, terminal connections and Studio with scripted input. Hands-on Windows 10 and 11 testing remains open. The optional Windows launcher is unsigned. Keep OS protections enabled.
- Unity compilation, Unreal Engine execution, MetaHuman workflows on actual characters, third-party servers and live provider authentication still need native verification. See [V64 notes](Origen_V64/V64_NOTES.md) for results and limitations.
- The nested gateway has its own [MIT license](Origen_V64/Core/origen-mcp/LICENSE) and [notices](Origen_V64/Core/origen-mcp/THIRD_PARTY_NOTICES.md). The [non-commercial license](LICENSE) applies to the original Origen code and documentation. See [site credits](docs/assets/NOTICE.txt). Third-party marks identify integrations. No endorsement is implied.

## Windows packaging

NSIS 3.11 can build the separate optional per-user setup from the same ZIP. From the tools directory, pass the trusted archive digest and an absolute output path to makensis as SHA and DEST defines. The installer embeds the same ZIP that the website serves. No signing key or automatic publication is included. Use the manual Windows review workflow on a disposable runner to check the host setup. A hosted Windows Server runner cannot replace hands-on Windows 10 and 11 testing.

For a reviewed source change, refresh the Core manifest deliberately with `python3 tools/package.py --refresh-core`, compare the new inventory with the change list and rerun the release tests. A normal `python3 tools/package.py` checks the existing inventory and refuses drift.
