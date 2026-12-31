import unittest, tempfile, os, hashlib
from pathlib import Path
from unittest.mock import patch
from executable_policy import trusted_uvx
from owner56 import evaluate
class Hardening(unittest.TestCase):
    def test_pin_required(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/('uvx.exe' if os.name=='nt' else 'uvx');p.write_bytes(b'fixture')
            for pin in ('','bad','0'*64):
                with patch.dict(os.environ,{'ORIGEN_UVX_PATH':str(p),'ORIGEN_UVX_SHA256':pin},clear=True):
                    with self.assertRaises(ValueError):trusted_uvx()
            with patch.dict(os.environ,{'ORIGEN_UVX_PATH':str(p)},clear=True):
                with self.assertRaises(ValueError):trusted_uvx()
            with patch.dict(os.environ,{'ORIGEN_UVX_PATH':str(p),'ORIGEN_UVX_SHA256':hashlib.sha256(p.read_bytes()).hexdigest()},clear=True):
                self.assertEqual(trusted_uvx(),p.resolve())
    def test_preflight(self):
        settings={'ORIGEN_PUBLIC_URL':'https://example.org','ORIGEN_ALLOWED_USER':'owner','ORIGEN_ALLOWED_USER_ID':'17'}
        r=evaluate({},settings);self.assertFalse(r['preflight_ok'])
        checks={k:True for k in r['checks'] if k not in ('node_hash_matches','node_config_hash_matches','uvx_hash_matches')}
        optional={k:True for k in ('node_hash_matches','node_config_hash_matches','uvx_hash_matches')}
        self.assertTrue(evaluate(dict(checks=checks,optional=optional),settings)['preflight_ok'])
        for k in optional:
            self.assertFalse(evaluate(dict(checks=checks,optional={**optional,k:'true'}),settings)['preflight_ok'])
        self.assertFalse(evaluate(dict(checks=checks,optional=optional),{**settings,'ORIGEN_STUDIO':'reviewed'})['preflight_ok'])
