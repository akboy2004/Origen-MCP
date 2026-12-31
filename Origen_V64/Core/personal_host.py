"""Zero-dependency local hosting checks for the existing Origen OAuth gateway.
Does not install packages, purchase services, change firewall, or handle OAuth tokens.
"""
import argparse
import importlib.util
import json
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from executable_policy import trusted_uvx
from workload_profile import select_profile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
HOST = '127.0.0.1'
PORT = 8767
URL = f'http://{HOST}:{PORT}/mcp'


def port_open():
    try:
        with socket.create_connection((HOST, PORT), timeout=1):
            return True
    except OSError:
        return False


def doctor(root=ROOT):
    try:
        trusted_uvx()
        uvx_ok = True
    except (OSError, ValueError):
        uvx_ok = False
    return {
        'python_3_11_or_newer': sys.version_info >= (3, 11),
        'professional_server_present': (root / 'professional_server.py').is_file(),
        'model_server_present': (root / 'model_server.py').is_file(),
        'fastmcp_available': importlib.util.find_spec('fastmcp') is not None,
        'mcp_available': importlib.util.find_spec('mcp') is not None,
        'jsonschema_available': importlib.util.find_spec('jsonschema') is not None and importlib.util.find_spec('referencing') is not None,
        'uvx_available': uvx_ok,
        'schema_worker_present': (root / 'schema_worker.py').is_file(),
        'cloudflared_available': bool(shutil.which('cloudflared')),
        'local_port_in_use': port_open(),
        'local_endpoint': URL,
        'paid_services_required': False,
        'workload_profile': select_profile().name,
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def validate_loopback_url(url):
    u = urlsplit(url)
    if (u.scheme != "http" or u.hostname != HOST or u.username is not None or u.password is not None
            or u.path != "/mcp" or u.query or u.fragment or not u.port
            or u.netloc != f"{HOST}:{u.port}" or any(ord(c) < 33 or ord(c) > 126 for c in url)):
        raise ValueError("Only a literal loopback MCP endpoint is allowed")
    return url


def check_anonymous(url=URL, timeout=5):
    """Conservative anonymous-access probe, not a complete OAuth/security audit."""
    validate_loopback_url(url)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    payload = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
        'protocolVersion': '2025-11-25', 'capabilities': {},
        'clientInfo': {'name': 'origen-local-check', 'version': '1'}}}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method='POST',
                                 headers={'Content-Type': 'application/json',
                                          'Accept': 'application/json, text/event-stream'})
    try:
        with opener.open(req, timeout=timeout) as response:
            status = response.status
    except urllib.error.HTTPError as exc:
        status = exc.code
        exc.close()
    except (OSError, urllib.error.URLError):
        return {'status': None, 'anonymous_denied': False, 'reason': 'local connection failed'}
    return {'status': status, 'anonymous_denied': status in (401, 403),
            'reason': 'anonymous initialize denied' if status in (401, 403) else 'not verified; do not publish'}


def start_local():
    checks = doctor()
    required = ('python_3_11_or_newer', 'professional_server_present',
                'model_server_present', 'fastmcp_available', 'mcp_available', 'jsonschema_available', 'uvx_available', 'schema_worker_present')
    missing = [name for name in required if not checks[name]]
    if missing:
        print('Missing prerequisites: ' + ', '.join(missing), file=sys.stderr)
        return 2
    if checks['local_port_in_use']:
        print('Port 8767 already in use; existing process was not touched.', file=sys.stderr)
        return 2
    # Inherit existing OAuth environment without reading or printing it.
    return subprocess.call([sys.executable, str(ROOT / 'professional_server.py')], cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('doctor', 'start', 'check'))
    args = parser.parse_args()
    if args.command == 'start':
        return start_local()
    result = doctor() if args.command == 'doctor' else check_anonymous()
    print(json.dumps(result, indent=2))
    return 0 if args.command == 'doctor' or result['anonymous_denied'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
