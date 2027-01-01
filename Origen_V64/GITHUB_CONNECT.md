# Connect an MCP from a GitHub link

**On your PC** · Open Connect MCP in Studio or launch ADD_MCP.cmd and open the private link. Paste the public repository root URL. Choose **Review connection**, check the release and publisher, then **Install & connect** only if you trust the software. Origen saves its compatible tools. Use **Continue in chat** to start a task.

A GitHub repository contains source files. Only a compatible MCP server provides tools. To work on an ordinary code repository, first connect a trusted GitHub or filesystem MCP with access to your project.

## First run

Use Node.js 24 LTS. Extract the full archive into a fresh folder and open PowerShell in Origen_V64. For Linux, replace .\ORIGEN.cmd with node origen.mjs in the commands below.

**Upgrading from V64 Continue or V64 GitHub Connect**. Finish pending work and close Studio, the gateway and clients. Run .\ORIGEN.cmd upgrade from the new folder and confirm with UPGRADE. The updater backs up the previous Core and preserves your Hub connections and queue. Skip this step on a fresh installation. Use only an unmodified supported installation.

## From ChatGPT or another connected MCP client

1. Follow the [connection guide](CHATGPT.md). Start your configured launcher, such as .\CHATGPT.cmd or .\ORIGEN.cmd cloudflare for the [optional owner profile](START_CHAT.md). Restart the client after updating, refresh its tool list and check that origen_github_connect is available.
2. Replace OWNER/REPO below with the trusted public repository and describe your actual task.

> Use Origen MCP. Connect https://github.com/OWNER/REPO with origen_github_connect. My task is to convert 3 metres to feet. Wait for my approval. After I share the connection result, collect it once and use origen_find_tools on that server to propose the next action.

3. Check the request in local Studio and choose **Review GitHub package**. Origen reads public GitHub and registry metadata. For standalone servers, it also fetches the source file before your install decision.
4. Verify the publisher, version, entry and digest. Choose **Install & connect** only if you trust the server and its dependencies. Discovery runs the software under your account without a sandbox. A review lasts up to ten minutes, subject to request expiry.
5. Check the new server name, compatible tools and skipped counts. Choose **Share result**. If the chat paused, ask it to check the existing ticket and continue the original task without reinstalling. Inspect the proposed tool and arguments before **Approve and run**. Review the result again before sharing it.
6. Next time, use origen_find_tools to search the saved server. After restarting the PC, launch the same mode again. Provider sign-in, gateway credentials and owner permissions can expire.

The optional HTTPS owner profile has a known issue renewing the same client after its seven-day approval expires. Manual chat remains available.

## From an ordinary web chat

Run .\ORIGEN.cmd chat and open the helper link on your PC. Enter a task and one public GitHub repository URL. Select **Request GitHub connection** and follow steps 3–5. Select **Check result**, then **Continue original task**. Follow the [manual chat steps](START_CHAT.md) to exchange prompts and JSON replies. Direct API use is optional and can incur charges.

## Supported repositories

Use a public root URL of the form https://github.com/OWNER/REPO without a branch, subfolder, query or token. The MCP must start over stdio without additional arguments, secrets or setup.

- **Standalone Node.js**. Put a self-contained server.mjs and exactly `{"schema":1,"transport":"stdio","entry":"server.mjs"}` in origen.mcp.json at the root. Each fetched file must fit within 512 KiB.
- **npm**. Root package.json declares an MCP dependency or mcpName, with one JS bin entry matching the current stable public release. Use an official Node installation with bundled npm 11.16 or newer. Origen checks registry links and SHA-512 integrity, disables lifecycle scripts and expects registry dependencies.
- **PyPI**. Use a root pyproject.toml with an mcp or fastmcp dependency, one project script and a matching published universal Python 3 wheel. Install Python 3.12 with the py launcher on Windows. On Linux use Python 3.11+ with venv and pip. Dependencies need compatible wheels.

Origen checks a snapshot of the default branch. For npm and PyPI the installed release is the displayed registry version, which can differ from the Git commit. A self-reported registry source link and package hash cannot establish who wrote the code. Only accept publishers and dependencies you trust. Repository instructions and shell commands in chat are never used as install commands.

Private repos, Docker images, monorepo subfolders, source builds and servers needing credentials require manual configuration. Use `.\ORIGEN.cmd connect` with the trusted server address or a configured local program. Keep private URLs, tokens and keys out of chat.

## Remove or change a server

Use `.\ORIGEN.cmd connect`, choose L to inspect or R with the alias and REMOVE to disconnect. Disconnecting leaves the installed folder in GitHubServers under the local OrigenMCP-V64 profile. It cannot undo changes made by the program. Installed servers stay pinned until replaced. If a folder changes or a call has an uncertain result, inspect it locally before retrying.
