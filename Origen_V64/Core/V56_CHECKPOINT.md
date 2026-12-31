# Origen MCP V56 | Private checkpoint

**28 December 2026** · Local desktop installer and Blender previews · Inherited gateway 0.34.0

Use the outer START_HERE.md for the short setup instructions. This version keeps the separate V55 and V52 guides for historical profiles. The Windows x64 launcher is an unsigned test binary. Its source lives in windows56. No existing computer, game project, external endpoint, login setting or sharing permission was changed during these tests.

## How V56 connects

The installer checks the package, runs eight transport probes and exercises the default diagnostic service. It stages a versioned per-user copy and checks the installed V56 server before registering the local stdio command. No server needs to be left running in a terminal. The local client starts that command. The default tools are the three gateway diagnostics, a packaged image sample and four preview operations. The gateway version describes the shared core. The client entry is named origen-v56.

Use a trusted source folder and Node installation. Keep the extracted folder for the controls. The installed command points to the per-user copy, so moving the extraction does not break registration. Install and removal preserve a previous config backup. Backups may include private keys or other settings. Close other writers before changing configuration. Exact marker checks reject changed managed blocks and some complex TOML. An external write racing the last replacement is still possible. Review conflicts locally, keep backups private and do not blindly restore outdated credentials. When exporting for another client, merge the single entry into its settings. An exported command can continue to run independently of a Codex registration.

## Local previews

| Tool | Behavior |
|---|---|
| origen_preview_request | Accepts only engine, shape, color and size_mm. Returns a private 30-minute ticket. No editor starts. |
| origen_preview_status | Reports the state for one ticket. The operator can pause and cancel independently. |
| origen_preview_collect | Returns a released PNG once. The state changes before delivery. Lost responses cannot be replayed. |
| origen_preview_cancel | Cancels an outstanding request. An already running local process can finish and leave files on disk. |

Use lowercase blender, unity or unreal. Choose cube or sphere, or local_mesh for Blender. Use lowercase six-digit RGB without a leading hash and integer sizes of 50 to 5000 mm. Unreal uses its default material. Authorization to render and authorization to release are separate. Review every image at full size. A ticket can be used by anyone who receives it. Client conversations and logs can contain tickets and returned images. No source paths or full meshes are requested by these tools.

The queue uses a private local SQLite file. Only ticket hashes are stored. The approved plan binds the job ID, engine, size, shape and color. External receipts include the job ID, plan digest, PNG digest and basic dimensions of the requested shape. These checks detect mix-ups. They cannot establish who rendered an image. The owner chooses whether to release the reviewed PNG. PNGs are decoded within size limits, stripped of metadata and recompressed. Images can still show private details.

### Blender and OBJ

The operator chooses a trusted Blender binary and confirms a local render in a new factory-empty background process. The scene uses CPU rendering and two threads. A private job folder contains an editable preview.blend and images. For local_mesh the operator also chooses a Z-up geometry-only OBJ and confirms MODEL. The local parser accepts up to 4 MiB, 50,000 vertices and 75,000 triangle or quad faces. Export with materials disabled and triangulate larger polygons. Coordinates are centered and normalized by the longest dimension. Names, UVs, source normals and original materials are discarded. The selected file and derived coordinates are checked again before rendering. Only a bounded coordinate and face array goes into the local geometry.json. Local disk outputs can contain copies of private geometry. No arbitrary import script or external material library is loaded. This is a shape review workflow. It does not preserve rigging, original units, surface materials, animation or topology attributes.

The included [test model](evidence/V56/bollard.obj) was exported from the V55 bollard. Compare the returned [mesh preview](evidence/V56/local_mesh.png) and [sphere preview](evidence/V56/released.png). The renderer can reject unsupported or degenerate geometry. If a render stops, inspect the job locally. Once the old process has stopped, open REVIEW again and select RECOVER for an existing complete Blender output. It checks for local files and validates the PNG without executing another render. It does not certify the contents of the .blend file. Incomplete jobs can be denied and requested again.

### Unity and Unreal

Use a disposable project with no sensitive content. The master game and an existing editor scene must stay separate. Select a matching pending request in REVIEW and choose y. Confirm the plan, keep the printed digest and use the job folder that appears.

1. In a disposable Unity project, place editors/OrigenCapture56.cs in Assets/Editor. Wait for compilation. Select Tools → Origen → Capture V56 preview. Choose the exact plan.json inside the job folder. Check the displayed digest before rendering. The utility attempts a separate preview scene and writes capture.png and capture.json locally. Inspect the result for pipeline or lighting problems.
2. For Unreal, use an empty disposable test level with editor Python, a perspective viewport and basic lighting. Copy the approved plan.json unchanged to Saved/OrigenPreview.json in this test project. Preserve any existing file by using a fresh project. Run editors/unreal_capture56.py in the editor. Check the digest and both confirmation prompts. Let the screenshot finish and inspect cleanup. Copy capture.png and capture.json from the newly logged Saved/OrigenV56-… directory back into the exact job folder. Discard the test level without saving.
3. Reopen REVIEW, select the same job and confirm import. Inspect review.png. Release only if correct. A mismatch stops the import. Do not edit receipts to make them pass.

The optional editors/metahuman_check56.py reads LOD and material information for a selected source Static Mesh in Unreal. It performs no identity creation, tracking, fitting, conversion or upload. Unity compilation and Unreal host APIs still need real editor tests. No native undo behavior is claimed.

## Recovery and privacy

Retries use fresh requests. Pause invalidates outstanding jobs, including released images awaiting collection. Resume only permits new ones. Queue expiry is enforced when accessed. Records expire after 30 minutes and are pruned on successful queue transactions. Job folders, sanitized geometry and backups are retained locally until the owner manages them. Retire preserves the private folder under a new name. Disconnecting this version does not revoke OAuth, close a separate editor or remove snippets in other clients. File digests detect changes against the supplied manifest. They cannot authenticate a publisher.

## What is verified and what is open

| Area | Tested here | Still needed |
|---|---|---|
| Client | Linux temporary config, actual Codex app-server discovery, separate MCP Python calls, menu flows and five exported snippets | Real account session, mobile and desktop ChatGPT, other named clients and a second PC |
| Blender | Real background renders, editable output creation, local model, restart and one-use collection with simulated approvals | Interactive user add-on, original material and rig fidelity, native Undo |
| Queue | Claimed-job recovery, interrupted SQLite transaction and four competing processes | Actual power failure and multi-engine recovery during real edits, prolonged workload and token measurements |
| Unity and Unreal | Local handoff, simulated receipts and mock Unreal behavior | Unity compile and render, actual Unreal screenshot and cleanup, interactive edits and MetaHuman workflow |
| Windows | Reproducible x64 binary and simulated control flow | Real launcher, ACL, DPAPI, Job Object, VM, startup and alert checks, trusted publisher signature and low-end PC benchmark |
| Remote | Local preflight reports missing requirements. Connected test server returned -32603. Cause unknown. | Compatible owner environment, OAuth sign-in, renewal, MFA, revocation, failover, browser, GUI and phone image delivery |

No public release, unattended replay, arbitrary project edits, cloud enrollment or automatic startup is enabled by the desktop profile. Existing opt-in advanced gateway features remain separate. See V55_CHECKPOINT.md for reviewed multi-step bindings and V52_GUIDE.md for the older owner profile. Continue from this ZIP after checking for a newer verified private build. Focus the next host pass on the native Windows flow, owner diagnostics and real disposable editor runs.

## Reproduction

Run from Core in a clean extraction with test dependencies. Keep output files outside the package. V56_RESULTS.json records the environment and scope. Historical test files contain previous results only.

- Run `node --test checks52.test.mjs checks55.test.mjs checks56.test.mjs` and `node crash56.mjs`. The latter deliberately interrupts only its own temporary writer process and tests competing local readers.
- Use `python -B -m unittest discover -v` for Python fixtures. Use `python -B codex56.py` to check discovery in a temporary Codex home and separately call the registered command with the MCP Python SDK. No paid model turn is used. Use `python -B profile56.py .` on Linux with pexpect to exercise the menu.
- Run `node acceptance56.mjs ABSOLUTE_BLENDER_PATH REVIEWED_BINARY_SHA256` with an approved local binary. Optional trailing arguments are a **new absolute PNG path** and then a trusted geometry-only OBJ path. This test simulates approval decisions and removes only its disposable home. The fixture image and outputs may contain the selected geometry.
- In origen-mcp, run `node --test --test-concurrency=2 tests/*.test.mjs` and `node scripts/soak.mjs 5000`. Rootless Linux tests use ORIGEN_PRLIMIT_SHA256 for a reviewed system prlimit binary. The soak uses synthetic services.
- Run `sh windows56/build.sh /new/absolute/path/OrigenConnect.exe` with compatible Linux GNU tools. On a Windows test account use the outer WINDOWS_TEST.cmd with trusted Node and Python for disposable installation, DPAPI and Job Object tests. A Windows host is necessary for those results. The binary remains unsigned. Do not turn off platform protections.
- On the owner PC run `python -B owner56.py` offline. Optional `--local` checks the known HTTP listener at 127.0.0.1 port 8767 without sending a bearer token. Use only with your existing trusted local listener. This check does not validate a provider login. Keep owner secrets out of chat, reports and source ZIPs.
