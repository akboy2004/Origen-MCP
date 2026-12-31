# Unity local agent (V0.12)

This is a personal-development foundation for Origen MCP, not an unrestricted PC automation agent. No project access is enabled by default. The model can call approved tools only on supported MCP hosts. Local ChatGPT host access is still unverified. No API key is required by the gateway itself.

## Start with a disposable copy

Use Node.js 22+ and extract the source archive. Keep the gateway configuration outside the Unity project. Save work and make an independent Git commit or project backup first. Example PowerShell (replace the copy path with your actual disposable copy):

```powershell
node src/cli.mjs project-bind 'D:\unity projects\india openworld game - test' read --reviewed
node src/cli.mjs project-info
node src/cli.mjs client-config codex
```

If using the local plugin, install/load it only with your host's supported procedure; the `mcp.json` uses the default gateway configuration. Restart the host after changing configuration. For an isolated connectivity check see `HOST_VERIFICATION.md` and `host-kit`. Do not assume ChatGPT browser/mobile can execute a local MCP process. A local receipt is evidence of local execution, not proof of host identity.

Ask the connected host to call `origen_project_info`, then `origen_project_list`, then `origen_project_read` on an approved file such as `ProjectSettings/ProjectVersion.txt`. No edits yet. Configure the existing Unity/Blender MCP servers using their installed configuration and review/pin actual tool schemas using the existing integration and approval flow. A synthetic fixture is not a real game engine test.

## Enable reviewed text edits

After verifying the disposable copy and the local host, locally bind the copy in `write` mode instead of `read`. Binding makes a new private backup directory; note its path and keep previous backup directories. This is not a switch available to an AI tool. Restart the actual host. The dashboard URL printed to stderr by the running gateway is private; open that exact URL locally for approvals. A separately started dashboard is not the same running approval session. If your host cannot expose the same gateway's local dashboard, do not enable writes until a supported approval flow is available.

Available tools:

- `origen_project_info`: project name, permitted directories and limits.
- `origen_project_list`: bounded directory entries, relative paths only.
- `origen_project_find`: bounded filename/path search (not content search).
- `origen_project_read`: read approved UTF-8 text and SHA-256.
- `origen_project_write`: approved full-text create/replace in existing `Assets` directories, requiring exact prior SHA-256 or `absent` for creation. Maximum 64 KiB of UTF-8. Review the actual content in the dashboard. Scripts can be compiled and may run automatically in Unity; approval is not a safety guarantee.

For a successful existing-file replacement, the gateway returns a backup receipt. To restore the previous content, stop concurrent edits, inspect the backup locally, and run:

```powershell
node src/cli.mjs project-restore RECEIPT --reviewed
```

Restore refuses to replace a later modification, and never automatically deletes a new file. Retain the independent project backup. `project-unbind` disables project access and retains backup files. Config restore/profile creation removes the project binding; rebind explicitly.

## Boundaries

Reads are limited to approved text extensions in Assets, Packages and ProjectSettings, capped at 128 KiB per file. Hidden paths, common secret filenames, absolute paths, symlinks/junctions, hardlinks, binary files and out-of-scope paths are rejected. Filename heuristics cannot guarantee source code contains no secrets; approved content is sent to the connected model. Writes are limited to selected text extensions in Assets, not scene YAML, packages, ProjectSettings or binaries. No deletion, arbitrary shell, generic process execution, automatic code execution tool, whole-PC access or background autonomous agent is provided by this module. Existing upstream MCP executables have separate OS privileges and are not constrained by these file checks. Directory checks and atomic replacement reduce common mistakes but do not provide OS sandboxing or race-proof security against concurrent local filesystem manipulation. Backups may contain source text; protect local account permissions and do not sync them to public repositories. Windows/macOS behavior, Unity compilation and actual host integration still require testing.
