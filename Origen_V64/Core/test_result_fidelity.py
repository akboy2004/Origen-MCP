import json
import unittest
from types import SimpleNamespace as NS
from result_fidelity import native_result, ResultPolicyError


def text(value): return NS(type='text', text=value)
def make(blocks, structured=None, error=False, raw=None):
    return NS(content=blocks, structuredContent=structured, isError=error,
              meta={'private':'must-not-be-promoted'},
              model_dump_json=lambda: raw if raw is not None else json.dumps({'content':[vars(x) for x in blocks], 'structuredContent':structured, 'isError':error}))

def convert(result, limit=24*1024*1024):
    return native_result(result, tool_result=NS, text_content=NS, limit=limit)

class Fidelity(unittest.TestCase):
    def test_multiple_native_images_and_text(self):
        original=[text('first\n  अक्षय'),NS(type='image',data='AAAA',mimeType='image/png'),text('last'),NS(type='image',data='BBBB',mimeType='image/jpeg')]
        r=convert(make(original))
        self.assertEqual(r.content,original)
        for a,b in zip(r.content,original): self.assertIs(a,b)
    def test_structured_fallback(self):
        original=[text('status only')]; data={'scene':{'vertices':345,'unicode':'भारत'},'warnings':[]}
        r=convert(make(original,data)); self.assertIs(r.structured_content,data)
        self.assertIs(r.content[0],original[0]); self.assertEqual(json.loads(r.content[1].text),data)
    def test_string_wrapper_not_duplicated(self):
        raw=' {"original": 1}\n'; r=convert(make([text(raw)],{'result':raw}))
        self.assertEqual(len(r.content),1); self.assertEqual(r.content[0].text,raw)
    def test_identical_json_not_duplicated(self):
        r=convert(make([text('{"x":1}')],{'x':1})); self.assertEqual(len(r.content),1)
    def test_empty_structured_object_visible(self):
        r=convert(make([],{})); self.assertEqual(r.content[0].text,'{}')
    def test_embedded_resource_and_audio_preserved(self):
        blocks=[NS(type='resource',resource={'uri':'file:///not-fetched','text':'abc'}),NS(type='audio',data='AA',mimeType='audio/wav')]
        self.assertEqual(convert(make(blocks)).content,blocks)
    def test_no_result_metadata_promotion(self):
        r=convert(make([text('ok')])); self.assertNotIn('private',str(vars(r)))
    def test_upstream_error_is_native_and_sanitized(self):
        r=convert(make([text('fixture-secret')],{'private':'fixture-secret'},True))
        self.assertTrue(r.is_error); self.assertIn('MCP_UPSTREAM_ERROR',r.content[0].text); self.assertNotIn('fixture-secret',str(vars(r)))
    def test_oversize_rejected_not_truncated(self):
        with self.assertRaises(ResultPolicyError): convert(make([text('x'*200)]),100)
    def test_combined_fallback_cap(self):
        with self.assertRaises(ResultPolicyError): convert(make([text('x')],{'x':'q'*120}),250)
    def test_nonfinite_rejected(self):
        with self.assertRaises(ResultPolicyError): convert(make([],{'x':float('nan')}))
    def test_non_object_rejected(self):
        with self.assertRaises(ResultPolicyError): convert(make([],['x']))

if __name__=='__main__': unittest.main()
