import ast
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
import personal_host as host


class HostTests(unittest.TestCase):
    def probe(self, status):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(status)
                self.end_headers()
            def log_message(self, *args):
                pass
        with HTTPServer(('127.0.0.1', 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                return host.check_anonymous(f'http://127.0.0.1:{server.server_port}/mcp')
            finally:
                server.shutdown()
                thread.join()

    def test_unauthenticated_denials(self):
        for status in (401, 403):
            self.assertTrue(self.probe(status)['anonymous_denied'])

    def test_fail_closed(self):
        for status in (200, 302, 404, 500):
            self.assertFalse(self.probe(status)['anonymous_denied'])

    def test_existing_process_untouched(self):
        checks = {k: True for k in ('python_3_11_or_newer','professional_server_present',
                   'model_server_present','fastmcp_available','mcp_available','jsonschema_available','uvx_available','schema_worker_present','local_port_in_use')}
        with patch.object(host, 'doctor', return_value=checks), patch.object(host.subprocess, 'call') as call:
            self.assertEqual(host.start_local(), 2)
            call.assert_not_called()

    def test_missing_model_prevents_start(self):
        checks = {k: True for k in ('python_3_11_or_newer','professional_server_present',
                   'fastmcp_available','mcp_available','jsonschema_available','uvx_available','schema_worker_present')}
        checks['model_server_present'] = False
        with patch.object(host, 'doctor', return_value=checks), patch.object(host.subprocess, 'call') as call:
            self.assertEqual(host.start_local(), 2)
            call.assert_not_called()

    def test_existing_tool_names_preserved(self):
        tree = ast.parse((Path(__file__).parent / 'professional_server.py').read_text())
        names = {n.name for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)}
        self.assertTrue({'origen_blender_inspection_schema','origen_blender_mesh_inspect',
                         'origen_blender_inspect_views','origen_blender_cc0_search'} <= names)

if __name__ == '__main__':
    unittest.main()
