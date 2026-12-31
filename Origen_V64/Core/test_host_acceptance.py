import base64,json,tempfile,unittest
from pathlib import Path
from host_acceptance import compare,load_result

class HostAcceptance(unittest.TestCase):
    def fixture(self):
        return {'content':[{'type':'text','text':'original'},{'type':'image','mimeType':'image/png','data':base64.b64encode(b'example').decode()}],'structuredContent':{'a':1,'b':[2]},'isError':False}
    def test_exact_and_json_order(self):
        a=self.fixture(); b=self.fixture(); b['structuredContent']={'b':[2],'a':1}; r=compare(a,b); self.assertTrue(r['identical_native_result']); self.assertEqual(r['binary_blocks'][0]['sha256'],r['binary_blocks'][1]['sha256'])
    def test_reordered_content_rejected(self):
        a=self.fixture(); b=self.fixture(); b['content'].reverse(); self.assertFalse(compare(a,b)['content_order_and_values_match'])
    def test_changed_image_and_error(self):
        a=self.fixture(); b=self.fixture(); b['content'][1]['data']='AA=='; b['isError']=True; r=compare(a,b); self.assertEqual(r['different_block_indices'],[1]); self.assertFalse(r['error_flag_match'])
    def test_missing_structured_result(self):
        a=self.fixture(); b=self.fixture(); del b['structuredContent']; self.assertFalse(compare(a,b)['structured_content_match'])
    def test_capture_wrapper_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'capture.json'; p.write_text(json.dumps({'jsonrpc':'2.0','id':1,'result':self.fixture()})); self.assertEqual(load_result(p),self.fixture()); p.write_text('{"content":[],"content":[]}'); self.assertRaises(ValueError,load_result,p)

if __name__=='__main__': unittest.main()
