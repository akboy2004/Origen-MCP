"""Bounded security helpers for the existing Blender inspection adapter."""
import asyncio
import json
import logging
import math
import os
import sys
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

LOG = logging.getLogger('origen.security')
DIALECTS = {'http://json-schema.org/draft-07/schema#',
            'https://json-schema.org/draft/2019-09/schema',
            'https://json-schema.org/draft/2020-12/schema'}


class BusyError(RuntimeError):
    pass


class Admission:
    def __init__(self, maximum=4, queue_timeout=15, total_timeout=60, per_minute=60):
        if maximum < 1 or per_minute < 1 or queue_timeout <= 0 or total_timeout <= 0:
            raise ValueError('Invalid admission policy')
        self.maximum = maximum
        self.queue_timeout = queue_timeout
        self.total_timeout = total_timeout
        self.per_minute = per_minute
        self.pending = 0
        self.recent = deque()

    @asynccontextmanager
    async def enter(self, lock):
        now = time.monotonic()
        while self.recent and self.recent[0] <= now - 60:
            self.recent.popleft()
        if self.pending >= self.maximum or len(self.recent) >= self.per_minute:
            raise BusyError('Blender inspection busy; retry later')
        self.recent.append(now)
        self.pending += 1
        acquired = False
        try:
            async with asyncio.timeout(self.total_timeout):
                try:
                    async with asyncio.timeout(self.queue_timeout):
                        await lock.acquire()
                        acquired = True
                except TimeoutError:
                    raise BusyError('Blender inspection queue timeout') from None
                yield
        finally:
            if acquired:
                lock.release()
            self.pending -= 1


def bounded_json(value, byte_limit, max_nodes=12000, max_depth=32):
    """Bound shape before serialization, including cycles and huge scalar values."""
    stack = [(value, 0)]
    nodes = chars = 0
    while stack:
        node, depth = stack.pop()
        nodes += 1
        if nodes > max_nodes or depth > max_depth:
            raise ValueError('JSON structure exceeds safety limit')
        if isinstance(node, dict):
            if len(node) > max_nodes - nodes or any(not isinstance(k, str) for k in node):
                raise ValueError('Invalid JSON object')
            for k, v in node.items():
                chars += len(k)
                stack.append((v, depth+1))
        elif isinstance(node, list):
            if len(node) > max_nodes - nodes:
                raise ValueError('JSON array exceeds safety limit')
            stack.extend((v, depth+1) for v in node)
        elif isinstance(node, str):
            chars += len(node)
        elif isinstance(node, bool) or node is None:
            pass
        elif isinstance(node, int):
            if node.bit_length() > 1024:
                raise ValueError('JSON integer exceeds safety limit')
        elif isinstance(node, float):
            if not math.isfinite(node):
                raise ValueError('Invalid JSON number')
        else:
            raise ValueError('Invalid JSON type')
        if chars > byte_limit or len(stack) > max_nodes:
            raise ValueError('JSON exceeds safety limit')
    try:
        raw = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')
    except (TypeError, ValueError, RecursionError):
        raise ValueError('Invalid JSON') from None
    if len(raw) > byte_limit:
        raise ValueError('JSON exceeds safety limit')
    return raw


def schema_payload(schema, supplied=None):
    bounded_json(schema, 256_000, max_nodes=6000)
    if not isinstance(schema, dict):
        raise ValueError('Invalid upstream schema')
    # Inspect only actual schema nodes (ordinary properties named id are valid).
    # References must target recognized schema locations, not arbitrary annotation data.
    def escape(key):
        return key.replace('~', '~0').replace('/', '~1')
    stack = [(schema, '#')]
    known, refs = set(), []
    maps = ('properties', 'patternProperties', '$defs', 'definitions', 'dependentSchemas')
    singles = ('additionalProperties', 'additionalItems', 'unevaluatedProperties',
               'unevaluatedItems', 'propertyNames', 'contains', 'not', 'if', 'then', 'else', 'contentSchema')
    lists = ('allOf', 'anyOf', 'oneOf', 'prefixItems')
    while stack:
        node, path = stack.pop()
        known.add(path)
        if isinstance(node, bool):
            continue
        if not isinstance(node, dict):
            raise ValueError('Invalid subschema')
        if '$schema' in node and (path != '#' or not isinstance(node['$schema'], str) or node['$schema'] not in DIALECTS):
            raise ValueError('Unsupported schema dialect')
        if set(node) & {'$id', 'id', '$dynamicRef', '$recursiveRef', '$anchor', '$dynamicAnchor', '$recursiveAnchor'}:
            raise ValueError('Unsupported schema identifier or dynamic reference')
        if '$ref' in node:
            ref = node['$ref']
            if not isinstance(ref, str) or not ref.startswith('#/') or '%' in ref:
                raise ValueError('Only local JSON pointer references are supported')
            refs.append(ref)
        for key in maps + ('dependencies',):
            if key not in node:
                continue
            if not isinstance(node[key], dict):
                raise ValueError('Invalid schema map')
            for name, child in node[key].items():
                if key == 'dependencies' and isinstance(child, list):
                    continue
                stack.append((child, path+'/'+key+'/'+escape(name)))
        for key in singles:
            if key in node:
                stack.append((node[key], path+'/'+key))
        for key in lists:
            if key in node:
                if not isinstance(node[key], list):
                    raise ValueError('Invalid schema list')
                stack.extend((child, path+'/'+key+'/'+str(i)) for i, child in enumerate(node[key]))
        if 'items' in node:
            child = node['items']
            if isinstance(child, list):
                stack.extend((x, path+'/items/'+str(i)) for i, x in enumerate(child))
            else:
                stack.append((child, path+'/items'))
    if any(ref not in known for ref in refs):
        raise ValueError('Reference target is not a recognized subschema')
    if supplied is not None:
        if not isinstance(supplied, dict):
            raise ValueError('Expected JSON object arguments')
        bounded_json(supplied, 32_000, max_nodes=2000)
        props = schema.get('properties', {})
        if not isinstance(props, dict) or set(supplied) - set(props):
            raise ValueError('Unsupported upstream argument')
    return bounded_json([schema, supplied], 300_000, max_nodes=9000, max_depth=34)


def validate_arguments(schema, supplied):
    """Synchronous compatibility helper for trusted local tests only."""
    schema_payload(schema, supplied)
    from jsonschema import validators
    from referencing import Registry
    try:
        cls = validators.validator_for(schema)
        cls.check_schema(schema)
        if cls(schema, registry=Registry()).is_valid(supplied):
            return
    except Exception:
        pass
    raise ValueError('Arguments do not match upstream tool schema')


async def validate_isolated(schema, supplied=None, timeout=8):
    """Separate validator process keeps regex/ref evaluation off the server loop."""
    payload = schema_payload(schema, supplied)
    env_names = ('SYSTEMROOT', 'WINDIR', 'SYSTEMDRIVE', 'TEMP', 'TMP', 'HOME', 'USERPROFILE')
    env = {k: os.environ[k] for k in env_names if k in os.environ}
    proc = await asyncio.create_subprocess_exec(
        sys.executable, '-I', str(Path(__file__).resolve().with_name('schema_worker.py')),
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL, env=env,
    )
    try:
        async with asyncio.timeout(timeout):
            await proc.communicate(payload)
        if proc.returncode != 0:
            raise ValueError('Upstream schema or arguments rejected')
    except TimeoutError:
        raise ValueError('Upstream schema validation timed out') from None
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()


def sdk_field(obj, modern, legacy):
    """SDK 2 exposes snake_case fields where SDK 1 used wire aliases."""
    return getattr(obj, modern) if hasattr(obj, modern) else getattr(obj, legacy)


async def discover_tools(session, max_pages=32, max_tools=2048):
    found, seen = {}, set()
    cursor = None
    for _ in range(max_pages):
        if cursor is None:
            page = await session.list_tools()
        elif hasattr(page, "next_cursor"):
            from mcp.types import PaginatedRequestParams
            page = await session.list_tools(params=PaginatedRequestParams(cursor=cursor))
        else:
            page = await session.list_tools(cursor=cursor)
        for item in page.tools:
            if not isinstance(item.name, str) or not 1 <= len(item.name) <= 256 or item.name in found or len(found) >= max_tools:
                raise RuntimeError('Upstream tool listing invalid or exceeds safety limit')
            found[item.name] = item
        cursor = page.next_cursor if hasattr(page, 'next_cursor') else getattr(page, 'nextCursor', None)
        if cursor is None:
            return found
        if not isinstance(cursor, str) or not 1 <= len(cursor) <= 4096 or cursor in seen:
            raise RuntimeError('Invalid upstream pagination cursor')
        seen.add(cursor)
    raise RuntimeError('Upstream pagination safety limit reached')


def bound_result(result, limit=24 * 1024 * 1024):
    # SDK has already parsed the message; this is not a transport-level memory cap.
    raw = result.model_dump_json()
    if len(raw) > limit or len(raw.encode('utf-8')) > limit:
        raise ValueError('Upstream result too large; request fewer objects or smaller views')
    return result


@asynccontextmanager
async def audit(operation):
    start = time.monotonic()
    status = 'failed'
    try:
        yield
        status = 'ok'
    except asyncio.CancelledError:
        status = 'cancelled'
        raise
    finally:
        LOG.info(json.dumps({'event': 'blender_inspection', 'operation': operation,
                             'status': status, 'duration_ms': round((time.monotonic()-start)*1000)}))
