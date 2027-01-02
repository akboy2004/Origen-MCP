# One Origen connection for your MCP servers

[Connect an MCP from a public GitHub link](GITHUB_CONNECT.md) · With Origen connected, ask for `origen_github_connect` and give the repository URL and task. Review the package locally before installation.

[Start in two commands](START_CHAT.md) · Open **ADD_MCP.cmd** or run `.\ORIGEN.cmd mcp`. Paste the setup in the terminal and review the source. Type **CONNECT** and then `/quit`. Use `.\ORIGEN.cmd claude` for Claude Desktop, `.\ORIGEN.cmd chat` for manual web chat or `.\ORIGEN.cmd ai` for a supported cloud API. Cloud API requests require a key and may incur charges.

Connect a trusted MCP server once. All compatible tools discovered on that server become available to your private Origen connection and to local MCP clients. You can add or disconnect servers while the client is open. The AI searches by task. You do not have to choose tools, maintain an allowlist, or register each service in ChatGPT.

Use this build with a single trusted user. Everyone who can use the connection can see tool metadata, including future additions, and request work. You control execution and result sharing in Studio. Never publish Studio, its local URL, tickets, keys or private settings.

## First run

Verify the release ZIP against a trusted checksum, extract it to a new directory and open the Origen_V64 folder. Use a supported Node.js 24 LTS release. SETUP.cmd can offer WinGet on Windows. The Windows setup is unsigned and needs native validation. Keep OS protections on.

| Task | Windows | Linux, from Origen_V64 |
|---|---|---|
| Check installed files | CHECK.cmd | `node Core/launch61.mjs check` |
| Connect MCP | ADD_MCP.cmd | `node origen.mjs mcp` |
| Terminal setup | HUB.cmd | `node Core/launch61.mjs hub` |
| Link the official private tunnel once | LINK_CHATGPT.cmd | `node Core/launch61.mjs link` |
| Start ChatGPT Studio or paste mode | CHATGPT.cmd | `node Core/launch61.mjs chatgpt` |
| Export local MCP settings | OPTIONS.cmd → 6 | `node Core/launch61.mjs export` |
| Open Studio for local clients | STUDIO.cmd | `node Core/launch61.mjs studio` |
| Disable local tunnel auto-start | `node Core/launch61.mjs unlink` | `node Core/launch61.mjs unlink` |

### Connect your MCP servers

Open **ADD_MCP.cmd** on Windows or run `node origen.mjs mcp` on Linux. Paste a URL, command, supported GitHub repository or one server JSON at `origen >`. Check the publisher and arguments. Type **CONNECT** or press Enter to cancel. Package runners such as npx and uvx may download and execute third-party software. Use absolute script paths. Keep secret values out of commands.

Paste another setup or use `/mcp` for a saved list. Search with `/tools render`. Use `/remove design` and type **REMOVE** to disconnect the server named design. `/quit` exits. The console keeps your saved catalog on this PC.

For a custom name, enter `/mcp add design --url https://example.invalid/mcp` or `/mcp add design -- node "C:/My Tools/server.mjs"` at the Origen prompt with your real address or program.

### One-time command and manual entry

Run `.\ORIGEN.cmd connect` and paste a URL, command, GitHub link or one-line JSON at the first prompt. Review it and type **CONNECT**. For manual setup follow these steps.

1. Run HUB.cmd or the hub command. Enter **A** and a short unique alias such as design. Use letters, digits, underscores and hyphens. Begin with a letter or digit. The maximum is 48 characters.
2. Enter the real Streamable HTTP address from your provider, an absolute program path followed by its argument list as a JSON array, or one server JSON object. Replace these examples with values from your trusted service.

```text
http://127.0.0.1:3456/mcp
{"url":"https://example.invalid/mcp","tokenEnv":"HUB_DESIGN"}
{"command":"C:/Program Files/nodejs/node.exe","args":["C:/MCP/design/server.mjs"]}
{"command":"/usr/bin/node","args":["/opt/design/server.mjs"],"envAllow":["HUB_DESIGN"]}
```

3. Check the publisher, endpoint, local permissions and arguments. Type **CONNECT**. This contacts the server or starts the program immediately to request its catalog. A local program runs as you. Use trusted software with the minimum required permissions. Inspect the compatible and skipped counts. Repeat for each server. A service on another computer needs HTTPS.
4. Use **L** in the Hub to search or inspect the catalog. Use **R**, the alias and **REMOVE** to disconnect one server. This cancels pending work for that server. Check the actual service if a call was already running. After changes to a server's catalog, pinned tool schema, executable or absolute script, verify the new version and remove and add that server again. A normal restart keeps your connections.

Keep HTTP services running. Stdio servers start for discovery and each approved call, so they must work across independent sessions. Keep secrets out of command arguments, URLs, chat and saved files. Supply credentials through your local secret manager when starting the Hub and Studio. Use tokenEnv for bearer auth, apiKeyEnv for the API key header, or envAllow for named stdio variables. The Hub accepts environment names starting with HUB_ and uppercase letters. Keep credentials scoped to one service.

### Connect ChatGPT directly

Origen charges no connection fee. No Codex installation or inference key is required by Origen for direct ChatGPT use. This path depends on actual OpenAI permissions, private tunnel access, a separate runtime key and any applicable account limits or charges. Check your workspace before setup. No user key is included.

1. Follow the [official tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). Your ChatGPT workspace needs access to a custom MCP server with a tunnel. Use the matching organization in [Tunnels](https://platform.openai.com/settings/organization/tunnels). The operator creating it needs Tunnels Read and Manage. Runtime users and the principal creating the runtime key need Tunnels Read and Use.
2. Install the [official tunnel-client](https://github.com/openai/tunnel-client/releases/latest) on PATH. Verify the release. Use a local secret manager to supply a restricted runtime key through CONTROL_PLANE_API_KEY whenever launching the linked profile. Never give an admin key to the daemon.
3. Run LINK_CHATGPT.cmd once. Check the displayed program and fingerprint. Enter your tunnel ID and type **LINK**. The launcher creates the private origen64 profile, runs the official doctor check, saves the local client path and digest, and starts the client in the foreground. Use **EXISTING** only for a reviewed origen64 profile targeting the exact chatgpt64.mjs command shown by Origen. If setup stops after init, check the profile before using EXISTING.
4. Open the private terminal link locally. In **Direct · Secure MCP Tunnel**, click **Connect** once. Verify the client is polling. In [ChatGPT Plugins](https://chatgpt.com/plugins) use **+ → Add custom MCP server → Tunnel** when available. Pick the same private tunnel, restrict access to yourself and finish the account confirmation. Names and availability vary by workspace. Enable Origen in chat.
5. Keep the PC, terminal and Studio available. After normal shutdown, run **CHATGPT.cmd**. Origen reuses the saved profile and connection mode. Provider login expiry, permission changes or a changed tunnel binary can require attention. A new chat may require enabling the app again. Your provider controls those prompts.

For diagnosis, stop any duplicate daemon before using these official commands on a reviewed profile. The launcher normally runs both.

```sh
tunnel-client doctor --profile origen64 --explain
tunnel-client run --profile origen64
```

If you already operate the authenticated HTTPS service, follow [the owner checks](Core/OWNER62.md), start the separate chat_https64.py profile on the same machine as Studio, connect in **Direct · Owner HTTPS + OAuth**, and add the private authenticated HTTPS /mcp endpoint. The static website and Studio link cannot serve as an MCP endpoint.

### Use your tools

Start with this prompt in any connected client.

> Call origen_ping and origen_find_tools with {}. Summarize the servers and tool counts. Find the relevant tool for my task, show its server and arguments, and wait for my request before running it.

- The discovery call supports query, server and offset. It returns all server counts and a page of matching schemas. Continue using next as offset. The agent can use the matching tool directly through origen_request_tool with its exact route and arguments. Route IDs distinguish identical names from different servers. Treat third-party metadata and results as untrusted data.
- Inspect the server, action and arguments in Studio. **Approve and run** dispatches the request immediately. Review data carefully, then **Share result** or discard it. Your agent calls origen_studio_status and origen_studio_collect with its private ticket. Results can be collected once. Cancel pending work with origen_studio_cancel. A cancellation cannot undo an applied change. Inspect any uncertain outcome manually.
- [Native 3D requests](STUDIO_GUIDE.md) use a separate editor action after approval. Native editor support in the capabilities response does not establish that a program is installed or running.
- **Turn off** clears the saved ChatGPT connection mode and cancels outstanding ChatGPT requests. End the terminal session to stop the foreground daemon. Run the unlink command to forget local auto-start. Revoke provider access, tunnel and runtime key separately. Remove individual servers with HUB.cmd. Pause all jobs for an emergency stop and verify in-flight effects separately.

### Ordinary ChatGPT conversation without a connector

Run CHATGPT.cmd. Open **Paste a plan** and click **Connect**. Copy the starter instructions. For a Hub request use Find tools and Next page, inspect the relevant route and schema and provide only the needed information. Ask ChatGPT for one JSON object with route and arguments. Paste or import the response, click **Check plan**, inspect it, and click **Send for local review**. Approve the exact request. Inspect and copy the reviewed response back to chat yourself. This manual exchange works without an OpenAI API key. It does not create a live ChatGPT connection.

### Other MCP agents

Export the six snippets for Claude, Cursor, Gemini, VS Code, Codex and generic stdio clients. Merge the matching entry into your client's settings after backing them up. Keep its absolute paths. Restart the client and open Studio. Local clients use the installed Core/desktop64.mjs with Node and share the same Hub database under your OS account. Only one Studio instance should run. The ChatGPT Studio window also handles local requests. Exported settings have no control over ChatGPT account permissions.

### One action at a time

When a direct tunnel or HTTPS session is active, all clients share one Studio action at a time. You can still search or check status. Finish and collect the current result or cancel the request before starting another. Check uncertain results in the target application.

Studio retains up to 32 tickets for up to 30 minutes. The Hub, paired tools and GitHub connection requests share a limit of 12 submissions per minute. Cancelled calls still count. Provider limits apply separately.

### Scope

The Hub handles tools over stdio or Streamable HTTP. Maximum 50 servers, 1,500 tools per server, 2 MiB catalog budget per server, supported object schemas up to 14,000 bytes, arguments up to 16 KiB. Resource limits, timeouts and validation still apply. Text can be shortened after 6,000 bytes and structured output over 12,000 bytes can be omitted. Inspect the original service for binary or incomplete results. Legacy SSE, arbitrary raw sockets, interactive downstream OAuth, complex unsupported schema keywords, resources and prompts are outside this Hub profile. Claims about external software require testing against those actual services.
