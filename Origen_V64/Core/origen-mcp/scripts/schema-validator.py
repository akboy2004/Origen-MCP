"""Reviewed optional JSON Schema 2020-12 worker. Never fetch remote references."""
import json
import sys
from importlib.metadata import version

LIMIT = 524288
DIALECTS = {"https://json-schema.org/draft/2020-12/schema", "https://json-schema.org/draft/2020-12/schema#"}
SCHEMA_MAPS = ("$defs", "properties", "patternProperties", "dependentSchemas")
SCHEMA_ARRAYS = ("allOf", "anyOf", "oneOf", "prefixItems")
SCHEMA_SINGLE = ("items", "contains", "additionalProperties", "unevaluatedProperties", "unevaluatedItems", "propertyNames", "not", "if", "then", "else", "contentSchema")

def local_schema(schema):
    """Restrict schema locations, not instance values in enum/default/const."""
    if isinstance(schema, bool):
        return
    if not isinstance(schema, dict):
        raise ValueError("invalid schema")
    if "$schema" in schema and schema["$schema"] not in DIALECTS:
        raise ValueError("unsupported dialect")
    for key in ("$ref", "$dynamicRef"):
        if key in schema and (not isinstance(schema[key], str) or not schema[key].startswith("#")):
            raise ValueError("non-local references disabled")
    for key in SCHEMA_MAPS:
        if isinstance(schema.get(key), dict):
            for value in schema[key].values():
                local_schema(value)
    for key in SCHEMA_ARRAYS:
        if isinstance(schema.get(key), list):
            for value in schema[key]:
                local_schema(value)
    for key in SCHEMA_SINGLE:
        if key in schema:
            local_schema(schema[key])

def run():
    # Bound POSIX worker memory and CPU where supported. Windows has a parent deadline.
    try:
        import resource
        if hasattr(resource, "RLIMIT_AS"):
            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    except ImportError:
        pass
    from jsonschema import Draft202012Validator
    from referencing import Registry
    from referencing.exceptions import NoSuchResource
    data = sys.stdin.buffer.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("worker input exceeds limit")
    request = json.loads(data)
    if not isinstance(request, dict) or request.get("op") not in ("probe", "schema", "instance"):
        raise ValueError("invalid worker request")
    if version("jsonschema") != request["version"]:
        raise ValueError("validator version changed")
    if request["op"] == "probe":
        return
    schema = request["schema"]
    local_schema(schema)
    Draft202012Validator.check_schema(schema)
    if request["op"] == "schema":
        return
    if request["op"] != "instance":
        raise ValueError("unknown operation")
    def deny(uri):
        raise NoSuchResource(ref=uri)
    Draft202012Validator(schema, registry=Registry(retrieve=deny)).validate(request["value"])

try:
    run()
    print('{"ok":true}')
except Exception:
    # No exception details: schema/instance can contain sensitive values.
    print('{"ok":false}')
    sys.exit(1)
