import unittest
from unittest.mock import patch, AsyncMock
from dataclasses import FrozenInstanceError
from workload_profile import STANDARD, DETAILED, select_profile
from tool_policy import validate_policy
from test_adapter_contract import load_adapter
from test_result_fidelity import convert, make, text

class Profiles(unittest.TestCase):
    def test_default_unchanged(self):
        with patch.dict('os.environ',{},clear=True): self.assertIs(select_profile(),STANDARD)
        self.assertEqual((STANDARD.image_size,STANDARD.scene_items,STANDARD.result_bytes,STANDARD.total_timeout),(2000,150,24*1024*1024,60))
    def test_operator_opt_in(self):
        with patch.dict('os.environ',{'ORIGEN_WORKLOAD_PROFILE':'detailed'}): self.assertIs(select_profile(),DETAILED)
        with self.assertRaises(FrozenInstanceError): DETAILED.image_size=100000
    def test_invalid_profile_rejected(self):
        with self.assertRaises(ValueError): select_profile('unlimited')
    def test_larger_valid_workloads(self):
        for name,args in [('look',{'max_size':4096}),('get_scene_info',{'limit':500}),('look',{'mode':'frames','frames':list(range(24))}),('look',{'target':[f'Object {i}' for i in range(64)]})]:
            with self.subTest(name=name,args=args):
                with self.assertRaises(PermissionError): validate_policy(name,args,STANDARD)
                self.assertIs(validate_policy(name,args,DETAILED),args)
    def test_permissions_never_expanded(self):
        for name,args in [('execute_code',{}),('get_addon_status',{'update':True}),('look',{'image':'file:///fixture'}),('search_assets',{'source':'other','query':'x'}),('look',{'profile':'detailed'}),('look',{'max_size':4097})]:
            with self.subTest(name=name,args=args),self.assertRaises(PermissionError): validate_policy(name,args,DETAILED)
    def test_admission_matches_profile(self):
        with patch.dict('os.environ',{'ORIGEN_WORKLOAD_PROFILE':'detailed'}): a,_=load_adapter()
        self.assertEqual(a.ADMISSION.maximum,6);self.assertEqual(a.ADMISSION.total_timeout,240);self.assertEqual(a.ADMISSION.queue_timeout,45)

class AdapterProfiles(unittest.IsolatedAsyncioTestCase):
    async def test_detailed_native_requests_not_clamped(self):
        with patch.dict('os.environ',{'ORIGEN_WORKLOAD_PROFILE':'detailed'}): a,_=load_adapter()
        with patch.object(a,'upstream',new_callable=AsyncMock) as call:
            await a.origen_blender_inspect_views(max_size=4096,targets=['Car'])
            self.assertEqual(call.call_args.args[1]['max_size'],4096)
            self.assertEqual(len(call.call_args.args[1]['views']),6)
            await a.origen_blender_mesh_inspect(query='Car',limit=500)
            self.assertEqual(call.call_args.args[1]['limit'],500)
    async def test_standard_no_silent_downgrade(self):
        with patch.dict('os.environ',{'ORIGEN_WORKLOAD_PROFILE':'standard'}): a,_=load_adapter()
        with patch.object(a,'upstream',new_callable=AsyncMock) as call:
            for coro in [a.origen_blender_inspect_views(max_size=4096),a.origen_blender_mesh_inspect(limit=500),a.origen_blender_mesh_inspect(query='a'*151)]:
                with self.assertRaises(ValueError): await coro
            call.assert_not_called()
    async def test_detailed_still_requires_owner(self):
        with patch.dict('os.environ',{'ORIGEN_WORKLOAD_PROFILE':'detailed'}): a,_=load_adapter()
        a.require_owner.side_effect=PermissionError('denied')
        with self.assertRaises(PermissionError): await a.upstream('look',{'max_size':4096})
        a.stdio_client.assert_not_called()

class OutputCompatibility(unittest.TestCase):
    def test_pretty_json_original_order_preserved(self):
        raw=' {\n  "b": 2, "a": "भारत"\n } '
        block=text(raw);result=convert(make([block],{'a':'भारत','b':2}))
        self.assertEqual(len(result.content),1);self.assertIs(result.content[0],block)
    def test_duplicate_keys_do_not_suppress_fallback(self):
        self.assertEqual(len(convert(make([text('{"x":2,"x":1}')],{'x':1})).content),2)
    def test_boolean_not_equal_integer(self):
        self.assertEqual(len(convert(make([text('{"x":true}')],{'x':1})).content),2)
    def test_different_values_preserve_both(self):
        self.assertEqual(len(convert(make([text('{"x":2}')],{'x':1})).content),2)
