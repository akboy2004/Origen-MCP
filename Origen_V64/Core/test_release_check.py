import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import release_check as r

class ReleaseCheckTests(unittest.TestCase):
    def test_hashes_without_contents_or_secrets(self):
        with tempfile.TemporaryDirectory() as p:
            p=Path(p); (p/'server.py').write_text('fixture_secret'); (p/'.env').write_text('fixture_secret_2')
            report=r.report(p); raw=json.dumps(report)
            self.assertTrue(report['source_files']['server.py']['present']); self.assertNotIn('fixture_secret',raw); self.assertNotIn('.env',raw)
            self.assertFalse(report['base_source_available']); self.assertFalse(report['public_release_approved'])
    def test_complete_sources_still_not_public_approved(self):
        with tempfile.TemporaryDirectory() as p:
            p=Path(p)
            for n in r.SOURCES: (p/n).write_text('fixture')
            report=r.report(p);self.assertTrue(report['base_source_available']);self.assertFalse(report['public_release_approved'])
    def test_audit_missing_does_not_install(self):
        with patch.object(r,'versions',return_value={'pip-audit':None}),patch.object(r.subprocess,'run') as run:
            self.assertEqual(r.audit_dependencies()['status'],'not_installed');run.assert_not_called()
    def test_audit_success_and_skipped(self):
        with patch.object(r,'versions',return_value={'pip-audit':'fixture'}),patch.object(r.subprocess,'run') as run:
            for deps,code,status in [([{'name':'a','version':'1','vulns':[]}],0,'no_known_findings'),([{'name':'a','skip_reason':'private path'}],0,'incomplete'),([{'name':'a','version':'1','vulns':[{'id':'TEST','fix_versions':['2'],'description':'secret'}]}],1,'findings'),([],0,'incomplete')]:
                run.return_value=SimpleNamespace(stdout=json.dumps({'dependencies':deps}),returncode=code)
                result=r.audit_dependencies();self.assertEqual(result['status'],status);self.assertNotIn('secret',json.dumps(result));self.assertNotIn('private path',json.dumps(result))
