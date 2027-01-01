# Origen MCP · Continue in a cloud chat

If your current AI client runs out of usage, inspect the last action in Studio and in your project before continuing. Finish, collect or discard pending work. Check uncertain results manually. Repeating the same operation can duplicate a change. Your next AI provider has its own account requirements and limits.

## First connection

Install Node.js 24 LTS. Verify and extract the entire ZIP. Open PowerShell inside Origen_V64. On Linux, replace `.\ORIGEN.cmd` with `node origen.mjs` in these commands.

1. Open **ADD_MCP.cmd** or run `.\ORIGEN.cmd servers` and open the private link. Paste one MCP URL, command, single-server JSON or supported GitHub link. Review the source and confirm. Choose **Add another** to repeat, or **Continue in chat** to use the web chat helper. See [examples](CHATGPT.md). For a [GitHub installation](GITHUB_CONNECT.md) or a [native 3D editor](STUDIO_GUIDE.md), use its own setup.
2. Choose a client below. The Hub makes all compatible tools from connected servers available. These launchers allow one active Studio edit or Hub action at a time. Search and status calls are separate.
3. Later, start any external HTTP services you use, then launch your preferred client again. The catalog is stored under the same OS account. Use the new local link printed on each launch. Press Enter in the terminal to close the session.

### ChatGPT, Claude or Gemini on the web

Run **.\\ORIGEN.cmd chat** to open the manual helper. This mode requires no local model, Codex, API key or public tunnel.

1. Open the private link on the same PC. Never paste that link into chat.
2. Enter your task and the context you want to share. Select **Prepare prompt**. Review tool names, metadata and project details, then choose **Copy for chat** and paste the text into your web chat.
3. Paste one JSON reply into the helper. A search produces a follow-up prompt with available routes. Repeat the exchange until your task is ready for review.
4. Open Studio. Verify the ID, server, tool and arguments. **Approve and run** executes a tool call. A native editor request needs a reviewed plan and an action inside the editor.
5. Inspect the result, select **Share result**, then **Check result** in the helper. Remove private details before forwarding information to your chat. Choose **New task** to continue.

### Claude Desktop

Run Claude Desktop once and quit fully. Use **.\\ORIGEN.cmd claude** on Windows or **node origen.mjs claude** on macOS. Review the configuration path and type ADD to register the local entry. Origen backs up existing settings. Restart Claude Desktop and keep Studio open. Repeat the launcher command for later sessions. If the configuration conflicts, use an export and merge it manually.

> Use Origen MCP. Find the tool that can inspect my project. Request only one action, wait for my review, then collect the released result. Do not repeat a pending action.

Claude Desktop requires available account usage and local MCP support. Some Claude products can share account limits.

### Direct API requests

Check provider availability, pricing and model ID first. A chat subscription can have separate billing from API calls.

- [OpenAI](https://openai.com/api/pricing/) uses OPENAI_API_KEY and a gpt- model.
- [Gemini](https://ai.google.dev/gemini-api/docs/pricing) uses GEMINI_API_KEY and a gemini- model.
- [Anthropic](https://www.anthropic.com/pricing) uses ANTHROPIC_API_KEY and a claude- model.

Supply one provider key to your terminal through a secret manager. Keep it out of prompts, commands and files. Run **.\\ORIGEN.cmd ai** and enter the exact supported model ID. You can supply ORIGEN_CHAT_MODEL through the environment to remember it. Review each outgoing prompt and confirm each send. Additional searches may require more calls. Edit the result before sending it for a summary. On provider failure you can use a manual reply without retrying the original request.

### Other clients

Run `.\ORIGEN.cmd export` to create settings for six clients. Merge the right entry inside the supported client's configuration, restart it and use `.\ORIGEN.cmd studio` for review. On Linux and macOS replace `.\ORIGEN.cmd` with `node origen.mjs`. A saved checkpoint can be shared with a supported client through [project handoff](PROJECTS.md). Private transcripts, hidden model state and quotas never transfer. Only tools you connected and supported built-in actions are available. Proprietary Codex or Claude Code capabilities are not automatically imported.

## Optional direct ChatGPT MCP through Cloudflare

Use this only if [your account and workspace](https://help.openai.com/en/articles/12584461) allow a custom MCP server with OAuth. ChatGPT Free is not listed for this feature. This is an advanced owner preview. A live Cloudflare, GitHub and ChatGPT connection has not been tested. No service was published for you.

### One-time owner setup

1. Create a dedicated private [Workers VPC tunnel and HTTP Service](https://developers.cloudflare.com/workers-vpc/get-started/) in your Cloudflare account. Install the official cloudflared connector on the same PC. Use the Cloudflare Windows service, or configure foreground startup below. Set the VPC Service IPv4 to 127.0.0.1 and HTTP port to 8767. Use a dedicated service pointing only to the OAuth gateway. Never point it at Studio. Do not add public ingress for the tunnel. Record the Service ID, not the tunnel ID. Choose a new Worker name under your own workers.dev subdomain. No separate domain purchase is needed. [Workers VPC](https://developers.cloudflare.com/workers-vpc/platform/pricing/) is free in open beta. Workers quotas and pricing apply.
2. For foreground cloudflared startup, before setup set ORIGEN_CLOUDFLARED to the verified absolute executable path and ORIGEN_TUNNEL_FILE to a private, absolute, tunnel-scoped token file supported by your cloudflared version. Keep both outside the ZIP. If using the installed service, leave these variables unset. Do not run two connectors for this profile.
3. Use a separate GitHub OAuth App for this deployment. Homepage is your fixed HTTPS Worker origin. Callback is that origin plus /auth/callback. Keep credentials out of the Worker, project, command history, screenshots and chat. Supply ORIGEN_GITHUB_CLIENT_ID, ORIGEN_GITHUB_CLIENT_SECRET, ORIGEN_ALLOWED_USER, ORIGEN_ALLOWED_USER_ID (numeric GitHub user ID) and ORIGEN_AUDIT_KEY (independent 32 random bytes in hex) through your private secret manager. Keep the same private settings on later starts. Preserve any existing ORIGEN_STATE_DIR and FASTMCP_HOME. Back up owner state and independent audit information privately. Never reinitialize an existing deployment.
4. Install Python 3.12 and Node.js 24 LTS. Use an isolated Python environment matching the Core owner lock (Windows x64 or Linux x64). ORIGEN_OWNER_PYTHON may point to the absolute interpreter in your existing verified owner environment. The setup command can also create the environment and install pinned packages with your permission.

```powershell
.\ORIGEN.cmd setup-cloud
```

Enter the exact new Worker host such as origen.your-subdomain.workers.dev and your VPC Service ID. INSTALL creates an isolated Python environment, PACKAGES installs locked dependencies and INIT creates fresh private state for a first-time owner. Review the generated Worker configuration. DEPLOY runs Wrangler on your PC after confirmation. It may ask you to sign in and it publishes a public endpoint. Skip it to deploy manually with the command shown. Do not replace another Worker. The Worker serves only the supported OAuth and MCP paths. Its VPC binding must point to the dedicated authenticated service. Do not add a public dashboard. Verify the exact URL and the account before granting access. The configuration is stored separately from the ZIP under the private OrigenMCP-V64 profile.

### Daily startup

```powershell
.\ORIGEN.cmd cloudflare
```

Check the hostname and type START. The launcher starts the FastMCP owner service, verifies the local OAuth metadata and starts the configured foreground tunnel or relies on your Windows service. It opens a private Studio session. First use requires Direct · Owner HTTPS + OAuth → Connect in the local Studio window. In ChatGPT Plugins or Apps, add a custom MCP server once at the displayed HTTPS address ending in /mcp and complete GitHub OAuth. This login and app approval are controlled by the provider. Keep the terminal running. Test with origen_ping and origen_find_tools before requesting edits.

For a new client only, confirm the exact downstream OAuth client ID through your own enrollment records. In a separate terminal with the same private owner settings, run `.\ORIGEN.cmd enroll`. Enter the verified downstream ID and confirm APPROVE. Do not enter the GitHub secret, an access token or a code. This grants 7 days of local owner access. Existing records are retained. Follow [the owner guide](Core/OWNER62.md) for revocation or a new enrollment. Do not reset the registry to get around an expired record.

The URL stays the same while your Worker host, service binding and account stay configured. Credential rotation, enrollment expiry, changes to the verified Node or tunnel executable and service outages can require setup or login again. Enter closes Studio and child processes started by the launcher. A separately installed connector service and a deployed Worker remain managed in Cloudflare. Remove those separately when retiring the setup.
