"""Additive Origen Blender research/inspection tools for the existing test gateway.
Place alongside model_server.py. No modifications to existing gateway modules.
Run using the same FastMCP 4.2.9 environment and OAuth variables as before.
"""
import math
import logging
import os
from security_core import sdk_field, Admission, discover_tools, validate_isolated, audit
from executable_policy import trusted_uvx
from tool_policy import validate_policy
from workload_profile import select_profile
from result_fidelity import native_result, safe_failure, ResultPolicyError
from typing import Literal

from model_server import mcp, require_owner, BLENDER_LOCK
from fastmcp.tools import ToolResult
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import ToolAnnotations, TextContent

ALLOWED = frozenset({"get_scene_info", "look", "search_assets", "get_addon_status"})
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
SEARCH = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)
PROFILE = select_profile()
ADMISSION = Admission(maximum=PROFILE.pending, queue_timeout=PROFILE.queue_timeout,
                      total_timeout=PROFILE.total_timeout, per_minute=PROFILE.per_minute)
VIEWS = Literal["front", "back", "left", "right", "top", "three_quarter"]


def connection():
    # Existing pinned upstream and safe-mode configuration are preserved.
    executable = trusted_uvx()
    return StdioServerParameters(
        command=str(executable),
        args=["--offline", "--no-config", "mcp-for-blender@2.6.5", "--port", "9876"],
        env={"BLENDER_MCP_SAFE_MODE": "1", "DISABLE_TELEMETRY": "1",
             "BLENDER_MCP_DISABLE_TELEMETRY": "1"},
    )


async def upstream(name, args=None, schema_only=False):
    require_owner()
    if not isinstance(name, str) or name not in ALLOWED:
        raise PermissionError("Tool outside inspection allowlist")
    supplied = {} if args is None else args
    if not schema_only:
        validate_policy(name, supplied, PROFILE)
    async with ADMISSION.enter(BLENDER_LOCK):
        require_owner()  # Recheck after waiting, before any upstream process.
        async with audit(name):
            try:
                with open(os.devnull, "w", encoding="utf-8") as errlog:
                    async with stdio_client(connection(), errlog=errlog) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            items = await discover_tools(session)
                            if name not in items:
                                raise RuntimeError("Tool unavailable")
                            schema = sdk_field(items[name], "input_schema", "inputSchema")
                            await validate_isolated(schema, None if schema_only else supplied)
                            if schema_only:
                                require_owner()
                                return {"name": name, "input_schema": schema}
                            require_owner()  # Recheck after discovery/validation, before the tool runs.
                            result = await session.call_tool(name, arguments=supplied)
                            # A queued/long-running request must still be authorized when its data leaves.
                            require_owner()
                            return native_result(result, tool_result=ToolResult, text_content=TextContent, limit=PROFILE.result_bytes)
            except ResultPolicyError as exc:
                return safe_failure(ToolResult, TextContent, "MCP_RESULT_POLICY", str(exc))
            except PermissionError:
                raise PermissionError("Owner authorization required") from None
            except Exception:
                # Upstream error text and tracebacks may contain secrets or local paths.
                raise RuntimeError("Blender inspection failed; check local setup, installed schema and uvx cache") from None



@mcp.tool(annotations=READ)
async def origen_blender_inspection_schema(
    tool: Literal["get_scene_info", "look", "search_assets", "get_addon_status"]
) -> dict:
    """Read the actual installed upstream input schema. No changes to Blender."""
    return await upstream(tool, schema_only=True)


@mcp.tool(annotations=READ)
async def origen_blender_mesh_inspect(query: str = "", limit: int = 60) -> ToolResult:
    """Read object placement, materials, modifiers, and mesh topology from Blender."""
    if not 1 <= limit <= PROFILE.scene_items:
        raise ValueError(f"Scene limit must be 1–{PROFILE.scene_items} under the local {PROFILE.name} workload profile")
    args = {"fields": ["location", "size", "scale", "materials", "modifiers", "topology", "hidden"],
            "limit": limit}
    if query.strip():
        if len(query.strip()) > 150:
            raise ValueError("Scene query exceeds 150 characters; supply an exact shorter query")
        args["query"] = query.strip()
    return await upstream("get_scene_info", args)


@mcp.tool(annotations=READ)
async def origen_blender_inspect_views(
    mode: Literal["viewport", "camera", "angles", "frames"] = "angles",
    shading: Literal["solid", "material", "rendered", "wireframe", "xray"] = "solid",
    targets: list[str] | None = None,
    views: list[VIEWS] | None = None,
    max_size: int = 1600,
    distance: float | None = None,
    frames: list[int] | None = None,
) -> ToolResult:
    """Native image feedback; use exact object names, not collection names. Defaults to visible scene."""
    if not 200 <= max_size <= PROFILE.image_size:
        raise ValueError(f"Image size must be 200–{PROFILE.image_size} under the local {PROFILE.name} workload profile")
    args = {"mode": mode, "shading": shading, "max_size": max_size}
    if targets:
        if len(targets) > PROFILE.targets or any(not n.strip() or len(n) > 150 for n in targets):
            raise ValueError(f"Supply 1–{PROFILE.targets} valid exact object names")
        args["target"] = targets
    if mode == "angles":
        args["views"] = views or ["front", "back", "left", "right", "top", "three_quarter"]
        if len(args["views"]) > 6 or len(set(args["views"])) != len(args["views"]):
            raise ValueError("Supply at most six distinct angles")
    elif views:
        raise ValueError("views only applies to angles")
    if distance is not None:
        if mode not in {"angles", "frames"} or not math.isfinite(distance) or not 0.01 <= distance <= 10000:
            raise ValueError("Invalid viewing distance")
        args["distance"] = distance
    if frames is not None:
        if mode != "frames" or not 2 <= len(frames) <= PROFILE.frames or len(set(frames)) != len(frames):
            raise ValueError(f"Specify 2–{PROFILE.frames} distinct frame numbers in frames mode")
        args["frames"] = frames
    return await upstream("look", args)


@mcp.tool(annotations=SEARCH)
async def origen_blender_cc0_search(
    query: str, asset_type: Literal["hdris", "textures", "models", "all"] = "all", limit: int = 8
) -> ToolResult:
    """Search public Poly Haven CC0 assets only. No import, download, paid provider, or project upload."""
    query = query.strip()
    if not query or len(query) > 200:
        raise ValueError("Use a short public asset query")
    return await upstream("search_assets", {"source": "polyhaven", "query": query,
                                             "asset_type": asset_type, "limit": max(1, min(limit, 20))})


def main():
    # Keep the OAuth gateway on loopback; do not bind to all interfaces.
    logger = logging.getLogger("origen.security")
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.StreamHandler())
    logger.propagate = False
    raise SystemExit("Start gateway_v52.py for the guarded V52 entry point")


if __name__ == "__main__":
    main()
