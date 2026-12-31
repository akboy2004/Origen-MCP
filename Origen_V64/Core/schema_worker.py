"""Private bounded-input validation worker, launched only by the adapter.
Not a sandbox: runs reviewed dependencies under the current OS account.
"""
import json
import sys


def main():
    try:
        if sys.platform.startswith("linux"):
            import resource
            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
            resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
        from jsonschema import Draft7Validator, Draft201909Validator, Draft202012Validator
        from referencing import Registry
        raw = sys.stdin.buffer.read(300_001)
        if len(raw) > 300_000:
            return 2
        schema, args = json.loads(raw)
        dialects = {
            'http://json-schema.org/draft-07/schema#': Draft7Validator,
            'https://json-schema.org/draft/2019-09/schema': Draft201909Validator,
            'https://json-schema.org/draft/2020-12/schema': Draft202012Validator,
        }
        cls = dialects.get(schema.get('$schema', 'https://json-schema.org/draft/2020-12/schema'))
        if cls is None:
            return 2
        cls.check_schema(schema)
        if args is not None and not cls(schema, registry=Registry()).is_valid(args):
            return 2
        return 0
    except Exception:
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
