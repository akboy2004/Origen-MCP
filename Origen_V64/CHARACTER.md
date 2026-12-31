# Character controls

Start with [Studio](STUDIO_GUIDE.md). One action per reviewed request. Use only duplicate assets in scratch scenes. Inspect the active editor before applying each change.

## Blender • four-bone preview

Use Object Mode, unit scale 1.0, and select one disposable mesh without shape keys. Create weight groups named Jaw, Eye.L and Eye.R. Paint each region. Combined vertex weights must be at most one. Some mesh mass must remain for the head. Mesh modifiers are omitted.

Call `origen_metahuman_request` with `{"action":"rig_copy"}`. Review in Studio and run the usual Blender action. The adapter builds a separate mesh and armature. It computes group centers, normalizes the remaining head influence and attaches a skin modifier. Move Jaw in Pose Mode and inspect the copy against the source. The simple preview rig has no DNA, control board or automatic anatomical fitting. The two older Blender actions fit_surface and inflate_group still work on separate copies. See [mesh checks](Core/BLENDER62.md).

## Unreal 5.7 • experimental

Use an isolated /Game/OrigenLab/ level with compatible MetaHuman plugins. Run the usual Unreal adapter in [editor setup](Core/EDITORS62.md). Only the controlled Python fixtures ran here. Inspect transforms, eye and lip contours, eyelids, jaw movement, teeth, LOD changes and material slots before keeping any result.

1. For **track_neutral**, select one duplicate MetaHuman Identity with a valid neutral capture and exactly one promoted, trackable frame with no active contours. Save an exact matching 24-bit uncompressed BMP locally as Saved/OrigenLab/Neutral.bmp in the project. Use a standard 54-byte header, width and height 128–1280 and at most 1,048,576 pixels. Images and filenames do not come from the MCP client. The local operator confirms the match. A tracking_requested result only indicates submission. Wait for completion and inspect contour data before proceeding.
2. For **conform_identity**, check and enable the correct solve frames. Confirm the duplicate twice. Inspect the fitted result and alignment even on success.
3. For **fit_template**, select exactly two assets in the scratch folder. Use a duplicate MetaHuman Character open for editing and a matching template head Static Mesh or Skeletal Mesh with MetaHuman topology and vertex order. Confirm the target manually. The script fits the face, checks landmark counts and finite coordinates, then commits the in-memory face state. It does not fit separate eye or teeth meshes. No automatic save. An uncertain result requires inspection before further work.
4. For a local report run metahuman_preflight62.py or request **rig_report** after selecting the actor. Check the existing LOD and morph preview procedures in the editor guide.

## Optional Epic service

No MCP action can call the external auto-rig service. The separate rig63.py script is disabled by default and was tested only against simulated APIs. It requires a local operator to set the ORIGEN_EPIC_RIG environment flag to allow-service for a dedicated Unreal session, open one owned duplicate character in a scratch level, and run the script manually. Read the service terms, account rules, cost and data handling first. This can send character data to Epic. Do not use private or unlicensed assets. Two confirmation dialogs precede a joints-only request. A request is asynchronous and gives no guarantee of completion. Discard the temporary environment setting when done. No service request was made during development.

API references for UE 5.7

- [MetaHumanIdentity](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MetaHumanIdentity?application_version=5.7)
- [MetaHumanCharacterEditorSubsystem](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MetaHumanCharacterEditorSubsystem?application_version=5.7)
