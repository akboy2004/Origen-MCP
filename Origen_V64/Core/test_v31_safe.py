import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import operations_overview as o
from offline_payload_check import fixture, run
from host_acceptance import compare

class OverviewTests(unittest.TestCase):
    def test_missing_evidence(self): self.assertEqual(o.evidence(None)['sdk'],'Not verified')
    def test_report_allowlist_and_never_approves(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'report.json'; p.write_text(json.dumps({'schema_version':1,'sdk':{'status':'passed','token':'SECRET'},'host':{'dependency_audit':{'status':'no_known_findings','secret':'SECRET'}},'negative_loopback':{'negative_gate_passed':True},'remaining_blockers':['unknown SECRET'],'public_release_approved':True}))
            out=o.evidence(p); self.assertNotIn('SECRET',str(out)); self.assertIn('Saved report',out['source']); self.assertIn('Actual OAuth verifier review',out['gates']); self.assertIn('Additional unrecognized gates',out['gates']); self.assertIn('Original gateway source incomplete',out['gates'])
    def test_invalid_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r'; p.write_text('{'); self.assertEqual(o.evidence(p)['sdk'],'Not verified')
    def test_oversize_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r'; p.write_bytes(b' '*1048577); self.assertEqual(o.evidence(p)['sdk'],'Not verified')
    def test_network_rate(self):
        a={'timestamp':1,'network_sent_bytes':1024,'network_received_bytes':0}; b={'timestamp':3,'network_sent_bytes':3072,'network_received_bytes':4096}; self.assertEqual(o.network_rates(a,b),'Sent 1.0 KiB/s · received 2.0 KiB/s')
    def test_counter_reset(self):
        a={'timestamp':1,'network_sent_bytes':1024,'network_received_bytes':0}; b={'timestamp':3,'network_sent_bytes':0,'network_received_bytes':0}; self.assertIn('Unavailable',o.network_rates(a,b))
    def test_bad_clock(self):
        a={'timestamp':1,'network_sent_bytes':0,'network_received_bytes':0}; self.assertIn('Unavailable',o.network_rates(a,a))
    def test_collect_filters_route_and_no_gpu_exec(self):
        with patch.object(o,'snapshot',return_value={}) as s, patch.object(o,'status',return_value={'servers':[{'id':'a','transport':'stdio','approved':True,'pool':False,'token':'SECRET'}]}):
            r,_=o.collect('config','state'); s.assert_called_once_with(None,None); self.assertNotIn('SECRET',str(r)); self.assertEqual(r['routes'],[('a','stdio','Approved','Off')]); self.assertEqual(r['public_release'],'Not approved')
    def test_config_failure(self):
        with patch.object(o,'status',side_effect=ValueError('SECRET')): r,_=o.collect('x','y'); self.assertEqual(r['configuration'],'Configuration unavailable'); self.assertNotIn('SECRET',str(r))
class PayloadTests(unittest.TestCase):
    def test_roundtrip(self):
        r=run(64); self.assertTrue(r['native_result_identical']); self.assertEqual(r['binary_block_count'],2); self.assertFalse(r['public_release_approved'])
    def test_changed_order(self):
        a=fixture(16); b=json.loads(json.dumps(a)); b['content'][1],b['content'][3]=b['content'][3],b['content'][1]; self.assertFalse(compare(a,b)['content_order_and_values_match'])
    def test_invalid_size(self):
        with self.assertRaises(ValueError): fixture(99999)
if __name__=='__main__':unittest.main()
