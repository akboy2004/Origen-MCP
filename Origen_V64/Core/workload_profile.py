"""Operator-only workload selection. Not selectable by an MCP request.
Resource budgets are not permissions; the same tool policies apply to each profile.
"""
from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Workload:
    name: str
    scene_items: int
    image_size: int
    targets: int
    frames: int
    result_bytes: int
    queue_timeout: int
    total_timeout: int
    pending: int
    per_minute: int

STANDARD = Workload('standard',150,2000,32,12,24*1024*1024,15,60,4,60)
DETAILED = Workload('detailed',500,4096,64,24,64*1024*1024,45,240,6,60)
PROFILES = {p.name:p for p in (STANDARD,DETAILED)}

def select_profile(name=None):
    name = os.environ.get('ORIGEN_WORKLOAD_PROFILE','standard') if name is None else name
    if name not in PROFILES:
        raise ValueError('ORIGEN_WORKLOAD_PROFILE must be standard or detailed')
    return PROFILES[name]
