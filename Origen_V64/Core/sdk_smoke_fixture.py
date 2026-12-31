"""Synthetic MCP peer for an offline host SDK check. No external I/O except stdin/stdout."""
import json
import sys

TEXT = 'नमस्ते — Origen SDK fixture'
URI = 'fixture://acceptance/result'
# Valid small PNG; transport check, not a visual rendering check.
PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jJ2cAAAAASUVORK5CYII='
STRUCT = {'nested': [1, {'ok': True}], 'message': TEXT}
CONTENT = [{'type': 'text', 'text': TEXT}, {'type': 'image', 'mimeType': 'image/png', 'data': PNG}, {'type': 'image', 'mimeType': 'image/png', 'data': PNG}]
VERSION = '2025-11-25'


def dispatch(msg):
    if 'id' not in msg:
        return None
    method = msg.get('method'); params = msg.get('params', {})
    response = {'jsonrpc': '2.0', 'id': msg['id']}
    if method == 'initialize':
        result = {'protocolVersion': VERSION, 'capabilities': {'tools': {}, 'resources': {}, 'prompts': {}}, 'serverInfo': {'name': 'origen-sdk-fixture', 'version': '1'}}
    elif method == 'ping': result = {}
    elif method == 'tools/list': result = {'tools': [{'name': 'fixture', 'description': 'Synthetic native output', 'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}}]}
    elif method == 'tools/call' and params.get('name') == 'fixture': result = {'content': CONTENT, 'structuredContent': STRUCT, 'isError': False}
    elif method == 'resources/list': result = {'resources': [{'uri': URI, 'name': 'fixture', 'mimeType': 'text/plain'}]}
    elif method == 'resources/read' and params.get('uri') == URI: result = {'contents': [{'uri': URI, 'mimeType': 'text/plain', 'text': TEXT}]}
    elif method == 'prompts/list': result = {'prompts': [{'name': 'fixture'}]}
    elif method == 'prompts/get' and params.get('name') == 'fixture': result = {'messages': [{'role': 'user', 'content': {'type': 'text', 'text': TEXT}}]}
    else:
        response['error'] = {'code': -32601, 'message': 'Fixture method unavailable'}
        return response
    response['result'] = result
    return response


def main():
    for line in sys.stdin.buffer:
        msg = json.loads(line)
        result = dispatch(msg)
        if result is not None:
            sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode('utf-8') + b'\n')
            sys.stdout.buffer.flush()

if __name__ == '__main__': main()
