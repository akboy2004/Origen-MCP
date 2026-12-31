"""Guarded entry point. Optional studio RPCs add no editor execution or file paths."""
import os
from gateway_v51 import mcp,require_owner,serve
from studio_tools import register
if os.environ.get('ORIGEN_STUDIO')=='reviewed':
    register(mcp,require_owner)

if __name__=='__main__':
    serve()
