import unittest,io
from email.message import Message
from unittest.mock import Mock,patch
from oauth_metadata_check import validate_metadata,read_json,run,https_url,MAX_BYTES
R='https://mcp.example.test/mcp'; I='https://mcp.example.test'
class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.p={'resource':R,'authorization_servers':[I]}
        self.a={'issuer':I,'authorization_endpoint':I+'/authorize','token_endpoint':I+'/token','code_challenge_methods_supported':['S256']}
    def test_success_is_not_release(self):
        x=validate_metadata(self.p,self.a,R,I);self.assertTrue(x['metadata_gate_passed']);self.assertFalse(x['public_release_approved'])
    def test_wrong_audience(self):
        self.p['resource']=R+'/other';self.assertFalse(validate_metadata(self.p,self.a,R,I)['metadata_gate_passed'])
    def test_wrong_issuer(self):
        self.a['issuer']='https://other.example.test';self.assertFalse(validate_metadata(self.p,self.a,R,I)['metadata_gate_passed'])
    def test_missing_pkce(self):
        self.a['code_challenge_methods_supported']=['plain'];self.assertFalse(validate_metadata(self.p,self.a,R,I)['metadata_gate_passed'])
    def test_http_and_credentials(self):
        for u in ['http://example.test','https://user:pass@example.test','https://@example.test','https://example.test/#frag','https://example.test:99999','https://example.test\\x','https://example.test/\n']:
            self.assertFalse(https_url(u))
    def test_no_fetch_of_advertised_endpoint(self):
        self.a['token_endpoint']='https://other.example.test/token'
        with patch('oauth_metadata_check.read_json',side_effect=[self.p,self.a]) as read:
            self.assertTrue(run(R,I)['metadata_gate_passed']);self.assertEqual(read.call_count,2)
            self.assertTrue(all(c.args[1].startswith('http://127.0.0.1:8767/') for c in read.call_args_list))
    def test_external_probe_rejected(self):
        with self.assertRaises(ValueError):run(R,I,'https://other.example.test/mcp')
    def test_duplicate_and_oversize(self):
        for raw in [b'{"issuer":"a","issuer":"b"}',b'x'*(MAX_BYTES+1),b'{"x":NaN}']:
            class Response(io.BytesIO):
                status=200;headers=Message()
            Response.headers['Content-Type']='application/json'
            op=Mock();op.open.return_value=Response(raw)
            with self.assertRaises(ValueError):read_json(op,'http://127.0.0.1:8767/metadata')
    def test_unavailable_fail_closed(self):
        with patch('oauth_metadata_check.read_json',side_effect=OSError('secret')):
            x=run(R,I);self.assertFalse(x['metadata_gate_passed']);self.assertNotIn('secret',str(x))
