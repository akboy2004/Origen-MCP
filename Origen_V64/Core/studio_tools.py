from typing import Literal
import base64
import json
from mcp.types import ImageContent,TextContent,ToolAnnotations
from studio import propose,remote

def register(mcp,check):
    from fastmcp.tools import ToolResult
    modify=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=False)

    @mcp.tool(annotations=modify)
    async def origen_preview_request(engine:Literal['blender','unity','unreal'],shape:Literal['cube','sphere'],
                                     color:str,size_mm:int,parent:str='')->dict:
        """Queue a local preview only. Use lowercase six-digit RGB. Only Blender applies RGB automatically across versions."""
        return propose(check,engine,shape,color,size_mm,parent)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True,openWorldHint=False))
    async def origen_preview_history()->dict:
        """Resume this approved client's current review chain, including parent IDs."""
        return remote(check,'list')

    @mcp.tool(annotations=modify)
    async def origen_preview_cancel(job:str)->dict:
        """Prevent future collection. Does not undo work already performed."""
        return remote(check,'cancel',job)

    @mcp.tool(annotations=modify)
    async def origen_preview_collect(job:str)->ToolResult:
        """Collect one owner-released PNG once. An interrupted transfer is not replayed."""
        info,data=remote(check,'collect',job)
        return ToolResult(content=[TextContent(type='text',text=json.dumps(info)),
            ImageContent(type='image',mimeType='image/png',data=base64.b64encode(data).decode('ascii'))])
