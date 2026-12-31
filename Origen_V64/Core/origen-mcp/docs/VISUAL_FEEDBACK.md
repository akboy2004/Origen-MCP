# Visual feedback (0.18)

The gateway now supports a bounded, read-only file handoff for engine-generated PNG snapshots. It does not run a screen recorder, install game scripts automatically, or infer that a file is a genuine live frame. Direct upstream MCP image and error results retain their existing passthrough behavior. A capable host must actually render image content to the model.

## Preferred: existing engine screenshot tool

1. Bind a disposable Unity project and inspect the installed Unity MCP using `integration-check` (see ENGINE_COORDINATION.md).
2. Review and pin the engine's screenshot tool if it has one. Call that actual tool using its own exact schema and approvals. If it returns MCP image content, the gateway forwards it unchanged within its existing limits.
3. If the engine saves images instead, publish a PNG in `Assets/OrigenVisualFeedback/capture-<32 lowercase hex characters>.png`. Use a fresh ID per capture, write a temporary file in that same folder, then rename it to the final name without replacing an earlier capture. Do not use a reused ID. Treat any image as potentially sensitive and untrusted.
4. Invoke `origen_visual_read` with the reported `id` or `origen_visual_wait` with the ID and a locally meaningful `notBeforeMs` (Unix epoch milliseconds, allowing for filesystem timestamp precision). The wait does not request a screenshot or perform any other engine action; it only polls for the named final file, for at most 10 seconds. Missing publication, invalid image, stale timestamp and mismatched hash are errors; no substitute frame is returned.

## Optional Unity example (not compiled or tested in Unity here)

`examples/unity/OrigenVisualCapture.cs` is a manual Play Mode helper for a disposable Unity project. Review it first. Copy it into an approved test project's Assets, attach it to a test GameObject, enter Play Mode, then use the component context menu **Origen: Capture one Game View frame**. Keep Game View active. Read the capture ID from the Unity Console and call the gateway. The script uses Unity's documented `ScreenCapture.CaptureScreenshotAsTexture` after `WaitForEndOfFrame`, encodes once to PNG, and publishes the complete file. It never resizes or retries; if too large, select a smaller Game View and explicitly capture again. Remove the helper and test captures locally when finished. The helper does not run in player builds. Unity's frame wait may stall when switching away from Game View, and is not a batch-mode solution. No automatic installation, editor compilation, scene edit, or live engine test was performed by this release.

References: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/ScreenCapture.CaptureScreenshotAsTexture.html and https://docs.unity3d.com/6000.0/Documentation/ScriptReference/WaitForEndOfFrame.html

## Tools and constraints

- `origen_visual_list`: bounded metadata-only inventory of the dedicated folder, newest modification times first, explicit partial flag; no recursive scan or other file types.
- `origen_visual_read`: exact original PNG bytes, SHA-256, dimensions, file timestamp, and optional expected hash/freshness checks.
- `origen_visual_wait`: bounded, cancelable polling for an exact capture ID, with required freshness threshold; configuration is rechecked while waiting.
- New tools require a bound project and work in read-only mode. Linked paths and multi-link files are rejected. PNG structure, chunk CRCs, dimensions, and complete ending are checked without decoding pixels. This is not a complete image decoder or cryptographic source authentication; local timestamps can be changed, and content provenance is unverified. Max 1 MiB, 4096 x 4096; the existing 2 MiB wire cap is unchanged. Existing `origen_project_image` remains compatible with its prior behavior.
- No silent compression, truncation, automatic screenshot, desktop-wide capture, or command replay. Do not expose images containing private information. All images returned to the AI host may leave the local machine through that host.

## Tested scope

Synthetic PNG fixtures, real local stdio and HTTP sessions, byte equality, SHA-256, freshness rejection, CRC/structure checks, link rejection, bounded publication wait, cancellation, and config-change rejection. Live Unity/Blender capture, rendering quality and actual ChatGPT image reception require host testing.
