"""Forward approved MCP output natively, with explicit compatibility/error policy.
Never execute, dereference, summarize or reinterpret upstream content.
"""
import json
from security_core import sdk_field, bound_result

MAX_RESULT_BYTES = 24 * 1024 * 1024

class ResultPolicyError(ValueError):
    pass


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('Duplicate JSON key')
        obj[key] = value
    return obj


def equivalent_json_text(raw, structured):
    # Only suppress a fallback if the original text already contains exactly
    # equivalent JSON. Preserve order/format of original blocks; do not rewrite.
    if not raw.lstrip().startswith('{'):
        return False
    try:
        parsed = json.loads(raw, object_pairs_hook=unique_object)
        canonical = lambda obj: json.dumps(obj, sort_keys=True, ensure_ascii=True,
                                           allow_nan=False, separators=(',', ':'))
        return canonical(parsed) == canonical(structured)
    except (ValueError, TypeError, RecursionError, UnicodeError):
        return False


def native_result(result, *, tool_result, text_content, limit=MAX_RESULT_BYTES):
    """Preserve ordered success content and structured JSON; keep _meta private.

    Add a JSON TextContent fallback only if structured data isn't already present
    in text. This helps hosts which expose only content to their model. No file or
    resource links are fetched. Raw failure payloads may contain secrets; only a
    fixed diagnostic is exposed for failures. Limits reject, never truncate.
    """
    try:
        bound_result(result, limit)
    except ValueError:
        raise ResultPolicyError('MCP_OUTPUT_LIMIT: request fewer objects or smaller views') from None
    if sdk_field(result, "is_error", "isError"):
        return safe_failure(tool_result, text_content, 'MCP_UPSTREAM_ERROR',
                            'Upstream reported an error; consult the local Blender operator and retry only after correction.')
    content = list(result.content or [])
    structured = sdk_field(result, "structured_content", "structuredContent")
    if structured is not None:
        if not isinstance(structured, dict):
            raise ResultPolicyError('MCP_INVALID_RESULT: structured output is not an object')
        try:
            serialized = json.dumps(structured, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
            data_bytes = len(serialized.encode('utf-8'))
        except (TypeError, ValueError, UnicodeError, RecursionError):
            raise ResultPolicyError('MCP_INVALID_RESULT: structured output cannot be serialized') from None
        if data_bytes > limit:
            raise ResultPolicyError('MCP_OUTPUT_LIMIT: request fewer objects or smaller views')
        def matching_text(block):
            if getattr(block, 'type', None) != 'text':
                return False
            raw = getattr(block, 'text', None)
            if not isinstance(raw, str):
                return False
            # Common SDK wrapper: the original string is already native text.
            if set(structured) == {'result'} and isinstance(structured['result'], str) and raw == structured['result']:
                return True
            return raw == serialized or equivalent_json_text(raw, structured)
        if not any(matching_text(block) for block in content):
            # Account for the second representation and escaping, not just bytes.
            fallback = text_content(type='text', text=serialized)
            # Conservative cap: SDK envelope plus serialized fallback and overhead.
            if len(result.model_dump_json().encode('utf-8')) + len(json.dumps(serialized, ensure_ascii=True).encode('ascii')) + 128 > limit:
                raise ResultPolicyError('MCP_OUTPUT_LIMIT: complete result plus compatibility text exceeds limit; request smaller output')
            content.append(fallback)
    # Content blocks retain their types, bytes, order and annotations. Result-level
    # _meta is deliberately not promoted into model-visible text (may be private).
    return tool_result(content=content, structured_content=structured)


def safe_failure(tool_result, text_content, code, message):
    """Native tool error, not a fake successful JSON response."""
    return tool_result(content=[text_content(type='text', text=f'{code}: {message}')], is_error=True)
