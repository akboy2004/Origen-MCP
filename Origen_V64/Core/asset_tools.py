"""Poly Haven owner tools. External fetch is opt-in, import is a separate local review."""
import asyncio
import os
from typing import Literal
from bridge_access import root
from material_review import request
from polyhaven_assets import download
from mcp.types import ToolAnnotations

ANNOTATIONS=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=True)
Resolution=Literal['1k','2k','4k','8k']


def register(mcp,check):
    slot=asyncio.Lock()
    async def stage(asset_id,kind,resolution):
        if os.environ.get("ORIGEN_POLYHAVEN")!="reviewed":
            raise PermissionError("Downloads disabled")
        async with slot:
            check()
            # Never call a FastMCP dependency or use the SQLite connection from a worker.
            loop=asyncio.get_running_loop()
            stop=asyncio.Event()
            async def recheck():
                if stop.is_set():raise PermissionError("Request retired")
                check()
            def guard():
                asyncio.run_coroutine_threadsafe(recheck(),loop).result(timeout=5)
            cache=await asyncio.to_thread(root)
            worker=asyncio.create_task(asyncio.to_thread(download,cache/'cache',asset_id,kind,resolution,guard))
            try:
                return await asyncio.shield(worker)
            finally:
                stop.set()
                if not worker.done():
                    worker.add_done_callback(lambda t: None if t.cancelled() else t.exception())

    @mcp.tool(annotations=ANNOTATIONS)
    async def origen_polyhaven_texture(asset_id:str,resolution:Resolution='2k',create_material:bool=False)->dict:
        """Stage verified PBR maps. Local Blender operator applies the reviewed pack."""
        info=await stage(asset_id,'texture',resolution)
        if create_material:
            info['material']=request(info,check)
        return info

    @mcp.tool(annotations=ANNOTATIONS)
    async def origen_polyhaven_hdri(asset_id:str,resolution:Resolution='2k')->dict:
        """Stage a Poly Haven environment map for local review."""
        return await stage(asset_id,'hdri',resolution)

    @mcp.tool(annotations=ANNOTATIONS)
    async def origen_polyhaven_model(asset_id:str,resolution:Resolution='2k')->dict:
        """Stage a self-contained core glTF model for local review."""
        return await stage(asset_id,'model',resolution)
