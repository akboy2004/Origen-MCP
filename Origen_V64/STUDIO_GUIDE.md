# Origen Studio V64

This is a private editor build. The desktop install is independent of the optional web connector. Open the original extracted folder to run the launchers. Keep the installed copy clean so the installer can check its contents again.

## Pehla edit

1. Close Codex. Extract the complete ZIP and run **CONNECT.cmd**. Check the destination, press **Y** and Enter. Reopen Codex.
2. Open **STUDIO.cmd**. Open the private address it prints on the **same computer**. Keep the terminal open. The address gives approval rights until that process closes. Never paste it into a chat or expose it through a tunnel. After a reload, reopen the original private address.
3. Use a disposable editor scene. Prepare the adapter below once. Ask Codex to read `origen_studio_capabilities`, then send `origen_scene_request`. Keep the ticket private. A sample request follows.
4. Inspect the plan, engine, units and active scene. Select **Approve plan**, then run the matching editor action. Claim within 120 seconds of approval, before the ticket expires. A successful claim only authorizes one batch. Compare the displayed plan hash when the editor shows it.
5. Inspect the editor and numeric result, then choose **Share result**. Codex can now use `origen_studio_status` followed by `origen_studio_collect` with that ticket. Collection works once. If the result is missing, check the actual scene before creating another job.

```json
{
  "engine": "blender",
  "steps": [
    {"op":"box","id":"Curb","position_mm":[0,0,100],"scale_percent":[180,22,20],"rgb":"91887e","copies":4,"step_mm":[1900,0,0]},
    {"op":"inspect","id":"Curb_2"}
  ]
}
```

For Unity use Y for height and swap the Y and Z scale values. For Unreal remove RGB and use the selected-material workflow below. Positions are world millimetres, angles are XYZ degrees in each engine's own coordinate system and scale is a percentage of local mesh size. A 100% primitive is one metre across. Light power uses the native engine unit. Inspection returns counts and, when available, the last inspected object's position and size. It does not measure render quality.

## Native editor setup

Read [Blender](Core/BLENDER62.md) or [Unity, Unreal and MetaHuman](Core/EDITORS62.md) before using the adapters. The 61 filenames and OG61_ object names are retained. Load only the V64 copies. A native claim uses the approved engine slot on this account. Keep just the intended test instance active and check its scene yourself. The project and instance contract below applies to the separate MCP pairing feature.

| Editor | One-time setup | For each approved plan |
|---|---|---|
| Blender | In a disposable file, open the extracted Core/editors/blender61.py in the Text Editor and run the script. Keep link61.py next to it. Use Object Mode, unit scale 1. | Press F3 and search for **Origen Apply Reviewed Job**. Confirm. Use Undo immediately if needed. |
| Unity | Put Core/editors/OrigenStudio61.cs in Assets/Editor of a separate test project. Wait for compilation. Use **Tools → Origen → New Studio test scene**. | Select the additive test scene. Choose **Tools → Origen → Apply reviewed Studio job**. Ctrl+Z undoes a successful group. After a domain reload, create a fresh test scene. |
| Unreal | Enable editor Python and editor scripting tools in a test project. Save a disposable level in **/Game/OrigenLab/**, keep that level current and exit Play mode. Keep all extracted editor scripts together. | Use **Execute Python Script** and select Core/editors/unreal61.py. Confirm the plan in the editor. Use the native undo history for object batches. |
| MetaHuman | Use the Unreal workflow, appropriate MetaHuman plugins and copies of the source assets. | Run the same Unreal script for Unreal actions. Use Blender for the two mesh adjustments below. |

Never use the game master map for acceptance tests. Scripts do not save your game project. Save a reviewed copy from the editor if you want to retain it. Scene undo and compensation after an error depend on the editor. A lost result does not reverse an edit.

## Scene operations

- **box, sphere, cylinder, camera, light** create editable objects named OG61_ followed by the chosen id. Supply position_mm, rotation_deg or scale_percent as integer triples. Optional light power is 1–100000. Unity cameras start disabled.
- **mesh_copy** uses the active Blender mesh, a selected Unity Mesh or MeshFilter, or one selected Unreal Static Mesh. **duplicate** uses a previous Studio mesh id in the from field. These are mesh operations. Scripts, rigs and gameplay components are outside the copy contract.
- **transform** changes the supplied transform fields on an existing Studio id. **paint** takes six lowercase RGB digits in Blender or Unity. In Unreal select one Material Interface in the Content Browser, omit RGB and use paint to change slot 0. These operations target the first material slot. **inspect** reads the object.
- Each request carries 1–32 steps, expanded to at most 64 actions. Set copies and nonzero step_mm together on a creation step. Copies are suffixed _2, _3 and so on. Use unique ASCII letter-led IDs up to 24 characters, or 21 for array bases. Additional letters, digits and underscores are supported.

## Character actions

Call `origen_metahuman_request` with the action and only the required arguments.

| Action | Selection | What happens |
|---|---|---|
| source_report | One Unreal static source mesh | Reads vertex and material counts and highlights LOD anomalies. |
| rig_report | One scratch level character | Counts skeletal components, bones across components and material slots. |
| preview_lod | Scratch character, lod 0–8 | Sets forced LOD on eligible components. 0 restores automatic selection, 1 selects the highest detail. |
| preview_morph | Scratch character, name and weight_percent | Previews a named morph already present on compatible meshes. Use 0 to clear that weight. Animation systems can override this preview. |
| conform_identity | One duplicate Identity under /Game/OrigenLab/ with a tracked neutral promoted frame | Requests an extra local confirmation and calls Identity Face conform on supported builds. Checks the solver return code and conformed state. Review actual alignment in Unreal. No auto-rig, cloud submission or texture bake is invoked. |
| fit_surface | Active Blender mesh and one selected target | Adds a shape key on a copy by finding nearest target points within limit_mm. Start with aligned surfaces, small distances and low weights. Exclude eyes, teeth and unrelated surfaces from the target. |
| inflate_group | Active Blender mesh, vertex group name | Offsets vertices along normals weighted by the group. Useful for a controlled finger-thickness adjustment. |

Both Blender adjustments require weight_percent from 0 to 100 and limit_mm from 1 to 50. Use a base mesh without shape keys, up to 500,000 vertices. Select the resulting OG61_Adjustment copy to inspect the shape key. Hide the original manually for a clear comparison. This geometric approximation cannot establish anatomical accuracy. Check eyelids, lip contact, hand bends and skinning manually. These scripts do not generate a character from one photograph.

## Paired live tools

For general MCP servers start with [HUB.cmd and ChatGPT](CHATGPT.md). The following legacy editor profile adds project-specific checks.

Open **TOOLS.cmd**, enter the known port for a trusted local Streamable HTTP MCP endpoint at /mcp, inspect the names and schemas and type **PAIR**. Up to 128 compatible tools across eight ports can be paired. This is separate from the eight read-only status connections in OPTIONS.cmd. Enter a port with a leading minus to remove its Studio routes. A disconnect pauses requests and removes both kinds of pairing.

Use `origen_editor_catalog` to read five signatures at a time. Pass the chosen route and arguments to `origen_editor_request`. **Approve and run** dispatches one verified call immediately. Inspect the actual target project and exact arguments first. The gateway rechecks metadata before dispatch. Changed tools require re-pairing. Existing schemas must pass the local validator. This mode accepts a subset of editor MCP tools, excludes raw scripting tools and does not translate raw Blender sockets. A tool can misrepresent its behavior. Never pair untrusted services. No automatic undo or retry applies to external calls.

Each compatible tool in the upstream tools/list response must include a target alongside its inputSchema. For example, a server might advertise the following metadata.

```json
{"_meta":{"origen/target":{"project":"Lab_A","instance":"run42"}}}
```

Use opaque ASCII IDs of 1–64 characters starting with a letter or digit, followed by letters, digits, underscores or hyphens. Use a new instance ID on each launch. Check both against the editor before approving. Origen pins the full description including metadata, rechecks discovery and sends the same target in the tools/call params under _meta. The trusted editor must compare both IDs atomically at execution and reject mismatches. A proxy dropping metadata or an endpoint ignoring it is unsafe. A tool missing this binding is excluded from reviewed routes. The older status-only pairing is separate.

The shared local queue accepts at most 12 paired requests per 60 seconds. Canonical JSON arguments may occupy at most 16,384 bytes. Text from the paired editor is untrusted. The panel limits it to the first 6,000 UTF-8 bytes before local review. Safe structured JSON objects must satisfy the declared output schema when present. Beyond 12,000 canonical bytes the whole object is omitted. Check truncated, omittedBlocks and structuredOmitted before sharing. Treat any uncertain outcome, mismatched schema or lost response as potentially applied. Check the real editor and audit events. Never resend blindly. Discard any private output. Native metrics are restricted to numeric fields and status values. Use REVIEW.cmd for the separate PNG workflow.

## Privacy and recovery

- A request expires in 30 minutes or sooner if the initial owner token expires. A maximum of 32 Studio tickets and 24 preview tickets are retained during this window. Terminal tickets also occupy slots. Expired records are purged during subsequent queue activity. Local plans, arguments and results may remain in private SQLite files until then. Never submit secrets.
- Restarting Studio invalidates outstanding approvals. Previously running jobs may be uncertain. One native job can be approved or running per engine. Discard a pending approval to free its slot. If the editor or connection stops after claiming work, inspect the scene and mark it uncertain. Pause cancels queued requests and disables collection, including PNG requests. Actions already in progress can still finish.
- The Studio dashboard binds only to the current computer. Use **Save offline report** to generate a phone-friendly HTML summary with counts and a timestamp. It contains no arguments, file paths, credentials, scene names or live approval buttons. Remote ChatGPT operation is separate.
- Use OPTIONS.cmd for removal or pause. A backup may contain secrets. Never share installed Queue folders, setup backups or Studio session links.

## Adapter API references

- [Unreal Editor Actor Subsystem](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EditorActorSubsystem)
- [Unreal MetaHuman Identity Face](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MetaHumanIdentityFace)
- [Unreal Identity error codes](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/IdentityErrorCode)
- [Unity Editor Undo](https://docs.unity3d.com/ScriptReference/Undo.RegisterCreatedObjectUndo.html)

