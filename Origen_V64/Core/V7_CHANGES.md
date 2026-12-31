# V7 — MCP compatibility and workload profiles

This is an additive patch of the exact v6 ZIP, not a replacement for the OAuth gateway. All four inspection tool names and parameter signatures remain unchanged. Existing modelling and Unity tools live in the missing base project and were not changed or certified.

## Operator-selected budgets

Set the environment variable locally before starting the process (not via MCP):

```powershell
$env:ORIGEN_WORKLOAD_PROFILE = 'detailed'
python .\personal_host.py doctor
python .\personal_host.py start
```

Omit the variable or use `standard` to retain the v6 resource budgets. Restart only the process you launched after saving work. Invalid profiles fail at startup. Profile selection cannot be supplied as a tool argument. Both profiles retain owner authorization, independent tool policy, shared Blender lock, schema validation and the 60-per-minute admission cap.

| Adapter budget | standard | detailed |
|---|---:|---:|
| Scene item request | 150 | 500 |
| Requested image maximum dimension | 2000 | 4096 |
| Target objects | 32 | 64 |
| Explicit frames | 12 | 24 |
| Serialized result cap | 24 MiB | 64 MiB |
| Queue timeout | 15 s | 45 s |
| Overall cooperative timeout | 60 s | 240 s |
| Admitted active + queued operations | 4 | 6 |

These are adapter budgets, not guarantees of actual upstream image resolution, number of returned objects, HTTP tunnel timeout, context size, memory safety, or host support. The shared lock still serializes Blender inspection. Larger output may increase RAM/CPU use; standard remains default. If the standard profile cannot satisfy the requested scene item count or image size, it now raises a clear error instead of silently clamping. Long scene queries are rejected instead of silently truncated. Existing CC0 search defaults and clamping remain unchanged. The six named viewing angles remain available.

## Native output

The original content blocks, order, annotations and structured output remain intact. If existing text is valid JSON equivalent to the structured object, including reordered keys and pretty printing, the redundant compatibility text fallback is no longer appended. JSON with duplicate keys or different types/values does not qualify. Distinct text and structured JSON are still forwarded. Existing error sanitization and result cap remain; there is no silent truncation of successful results. No new external fetch, paid provider, or code execution permission has been added. The fallback matching is a synchronous bounded-by-result-size parse; it may increase memory and CPU for very large text blocks and is not a transport-level memory limit.

## Verification

82 distinct offline unit/mock/synthetic tests passed in three groups (58 + 9 + 15). The first combined run hit the execution environment timeout; the interrupted output is retained separately. The 13 new tests cover profile selection, operator-only permission boundary, detailed workload forwarding, explicit errors, and JSON fallback matching. Actual FastMCP/MCP libraries, Windows and Blender are not installed in this environment. No live service was changed. The original OAuth server source, dependency audit, revocation, session isolation, arbitrary Python isolation and full protocol/event integration are still release blockers. No public deployment is approved. No paid software or services required by this patch; electricity/internet/existing domain costs excluded.
