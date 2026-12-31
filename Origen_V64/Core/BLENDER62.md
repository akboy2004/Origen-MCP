# Blender acceptance and limits

V63 retains the adapter filename `editors/blender61.py` and object prefix `OG61_`. Always use the adapter and adjacent `link61.py` from the same extracted V63 folder. Keep the V61 version in its own process if you need to roll back.

## Try one edit

1. In a fresh, disposable Blender file use Object Mode and set **Scene Properties → Units → Unit Scale** to **1.0**. Leave the cursor anywhere. Positions are world millimetres with Z up. Other unit scales are rejected to prevent silent resizing. Choose **Text → Open**, select the external adapter and run it once. An internal pasted script has no trusted adjacent folder and is rejected. Switch back to the 3D Viewport.
2. Request a box and inspection from the client, review the exact plan in Studio and approve it. In the viewport choose **Object → Origen Apply Reviewed Job** or press **F3** and search for the same name. Confirm only after checking the active scene and selection. The adapter takes the next approved Blender job on this account. It cannot identify the intended file across simultaneous Blender windows.
3. Review both the changed scene and Studio metrics. Use **Ctrl+Z** to undo the batch or **Ctrl+Shift+Z** to redo it with the default Blender keymap. Undo does not change the Studio result. Share a result only if it is still accurate. If delivery is uncertain, inspect the scene before taking further action. The adapter never saves the file.

## What to inspect

- **mesh_copy** requires an active selected mesh. **duplicate** needs an existing Studio mesh id. Both create independent local geometry with the supplied transform, defaulting to the origin with unit scale and zero rotation. Materials remain shared references until replaced. Painting replaces slot zero on the copy and leaves the other slots alone. Existing animation and shape-key drivers are cleared on the copy, if any. Object-level material overrides are resolved on the copy. For pre-existing objects with an object-level slot zero, linked data or shared light data, painting is declined.
- Parenting, constraints, live modifiers and animation are excluded from the copy. Use a separately evaluated duplicate if a modifier's visible result is needed. The modifier warning counts omissions per operation. If you are preparing a character, duplicate a neutral mesh and safely apply only the modifiers you need on the disposable version first. Inspection reports base topology and Blender dimensions at the current frame. Dimensions can include evaluated modifiers. Do not interpret them as a topology measurement.
- **fit_surface** needs an active source and a second selected mesh, both aligned in world space. **inflate_group** uses a named vertex group on the active mesh. Both add a weighted shape key to a detached copy called `OG61_Adjustment` or its numbered successor. Selection returns to the original. Hide the source locally for inspection. Start with a small limit and low weight. Inspect eye sockets, lips and fingers separately in wireframe and section views.
- Shape sources must have no existing shape keys. Each shape input is capped at 500,000 vertices. A copy batch allows up to 1,000,000 vertices in aggregate, with separate aggregate limits of 3,000,000 edges, 3,000,000 face corners and 3,000,000 existing shape-key coordinates. Each shape input uses the same edge and corner caps. These geometry limits do not bound all custom attributes or guarantee a memory budget.
- The adapter rechecks approval during long loops and before committing the result. A failed check attempts to restore prior state and remove newly created data. An individual native operation may still block. A failure during final delivery can leave an applied edit. Avoid concurrent edits, especially to objects with matching Studio names and custom properties. These properties provide local identification only.

## Quality metrics

| Field | Interpretation |
|---|---|
| matched / limited | Vertices affected or, for a fit, outside the permitted nearest-surface distance. |
| normal_mismatches | Matched vertices whose world normal disagrees with the nearest triangle by more than 60 degrees. Missing normals, flipped winding and mirrored meshes may also flag. |
| crossing_samples / tested_paths | Displacement rays hitting a non-incident original face, out of up to 4,096 uniformly spaced vertex indices with measurable motion. Only the first hit per ray is checked. |
| folded_faces | Original triangles that collapse or turn through at least 90 degrees in local space at the preview weight. Existing degenerate triangles may flag. |
| ignored_modifiers | Number of modifiers omitted from the base mesh operation or topology count. |
| warnings | Count of nonzero warning categories. Review the detailed fields before sharing. |

These checks are heuristics. A clean report cannot establish semantic correspondence, rule out all self-intersections, certify a rig or establish a valid MetaHuman fit. Sampling may miss a local defect, a newly moving surface, or a narrow contact. No automatic correction or upload occurs.

## Reproduce in a disposable environment

Run the following commands from **Core** under a test account. Use a trusted Blender executable on PATH or an absolute path. The batch opens factory settings, uses synthetic data and requires background mode. The UI harness needs a local display and default English keymap. It creates a temporary home, starts a private loopback Studio process, approves only its own synthetic box, and drives Blender's event simulation API. Do not type in the test window. Software graphics and a cold shader cache can slow startup. If the harness times out, retain that result, inspect resource contention and rerun in isolation. The optional final argument to the Node script is the trusted Blender binary path.

```sh
blender --background --factory-startup --disable-autoexec -t 1 --python-exit-code 1 --python editors/blender_batch62.py
node editors/blender_ui62.mjs
```

## Earlier V62 evidence

Linux Blender 4.3.2 passed 16 of 16 native background tests. The final run under concurrent load took 48.675 seconds in the test runner and reported 295,336 KiB peak process RSS. A prior 16-case run before the Text Editor path fix took 6.034 seconds. These timings describe this host only.

The ten-operation batch created nine objects, changed two, inspected one and read back 1,500 × 1,200 × 3,000 mm at X = 500 mm. The 90,000-vertex fit matched all vertices and examined 4,091 paths. Copy tests accepted two 500,000-vertex inputs and rejected a third with rollback. Other tests covered material slots, modifiers, selection, shared data, nonuniform scale, withdrawn approval, synthetic head and finger surfaces, crossed layers and collapsed triangles.

The initial native UI trial could not find the operator in F3. Registering it in the Object menu fixed search, and two module-loaded runs passed. Three subsequent trials via **Text Editor → Run Script** failed. Blender supplied a virtual script path, so the connector could not find its sibling file. The adapter now resolves the loaded external text and checks it against the file on disk. The final Text Editor trial passed F3, local confirmation, Ctrl+Z, Ctrl+Shift+Z, a 625 mm readback and one-time collection. It used Blender's simulated keyboard events in a real Linux Blender window on a private virtual X display with software graphics.

The tests did not measure graphics-card memory, exercise Windows or verify performance on a GTX 1650. No real character asset, production scene, cloud service or AI account participated.

## Two local MCP endpoints

Run `node editors/paired_lab62.mjs` from Core in a disposable account with a trusted Blender on PATH. An optional argument specifies the Blender executable. Two factory-empty Blender processes run temporary test-only MCP endpoints on random loopback ports. Each accepts a limited set of synthetic actions on its own test scene. The harness exercises discovery, synthetic approval, target binding, dispatch and collection. One box per process was read back at X = 250 and 750 mm respectively. The unapproved dispatch and repeated collection were denied. These are real Blender mutations through first-party test servers. Third-party add-ons still need their own contract tests. Never run the lab as a general editor server.
