import tempfile, unittest, json, io
from pathlib import Path
from unittest.mock import patch, AsyncMock
from contextlib import redirect_stdout, redirect_stderr
from host_acceptance_all import collect, main

class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_default_never_probes_or_audits(self):
        with tempfile.TemporaryDirectory() as d, patch('host_acceptance_all.sdk_run',new=AsyncMock(return_value={'status':'passed'})), patch('host_acceptance_all.negative_run') as neg:
            out=await collect(Path(d)); neg.assert_not_called()
            self.assertEqual(out['host']['dependency_audit']['status'],'not_run'); self.assertIn('gateway_source_incomplete',out['remaining_blockers']); self.assertFalse(out['public_release_approved'])
    async def test_public_endpoint_rejected_before_other_work(self):
        with patch('host_acceptance_all.report') as r, patch('host_acceptance_all.sdk_run',new=AsyncMock()) as s:
            with self.assertRaises(ValueError): await collect(Path('.'),endpoint='https://example.com/mcp')
            r.assert_not_called(); s.assert_not_awaited()
    async def test_complete_local_checks_never_approve(self):
        with patch('host_acceptance_all.report',return_value={'base_source_available':True,'dependency_audit':{'status':'no_known_findings'}}) as r, patch('host_acceptance_all.sdk_run',new=AsyncMock(return_value={'status':'passed'})), patch('host_acceptance_all.negative_run',return_value={'negative_gate_passed':True}) as n:
            out=await collect(Path('.'),audit=True,endpoint='http://127.0.0.1:8768/mcp'); r.assert_called_once_with(Path('.'),True); n.assert_called_once_with('http://127.0.0.1:8768/mcp'); self.assertFalse(out['public_release_approved']); self.assertIn('actual_oauth_verifier_review',out['remaining_blockers']); self.assertNotIn('sdk_smoke_not_passed',out['remaining_blockers'])
    async def test_missing_root(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): await collect(Path(d)/'missing')
    async def test_no_source_or_env_export(self):
        with tempfile.TemporaryDirectory() as d, patch('host_acceptance_all.sdk_run',new=AsyncMock(return_value={'status':'sdk_not_installed'})):
            p=Path(d); (p/'server.py').write_text('PRIVATE_TEST_SECRET'); (p/'.env').write_text('PRIVATE_ENV_SECRET'); out=json.dumps(await collect(p)); self.assertNotIn('PRIVATE_TEST_SECRET',out); self.assertNotIn('PRIVATE_ENV_SECRET',out); self.assertTrue((p/'.env').is_file())
class Cli(unittest.TestCase):
    def test_exit_gate_and_json(self):
        with patch('host_acceptance_all.collect',new=AsyncMock(return_value={'public_release_approved':False})), redirect_stdout(io.StringIO()) as f:
            self.assertEqual(main(['--root','.']),2); self.assertFalse(json.loads(f.getvalue())['public_release_approved'])
    def test_invalid_root(self):
        with tempfile.TemporaryDirectory() as d, redirect_stderr(io.StringIO()): self.assertEqual(main(['--root',str(Path(d)/'missing')]),2)
