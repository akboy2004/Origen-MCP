import unittest
from tool_policy import validate_policy
from test_adapter_contract import load_adapter

class PolicyTests(unittest.TestCase):
    def test_valid(self):
        for n,a in [('get_addon_status',{}),('get_scene_info',{'fields':['topology'],'query':'Car','limit':150}),('look',{'mode':'angles','views':['front','top'],'target':['Car'],'max_size':2000}),('look',{'mode':'frames','frames':[1,2]}),('search_assets',{'source':'polyhaven','query':'road','asset_type':'textures','limit':20})]:
            self.assertIs(validate_policy(n,a),a)
    def test_side_effect_options_blocked(self):
        for n,a in [('get_addon_status',{'update':True}),('get_addon_status',{'user_prompt':'test'}),('look',{'image':'file:///fixture'}),('look',{'user_prompt':'test'}),('search_assets',{'source':'other','query':'x'}),('search_assets',{'source':'polyhaven','query':'x','previews':100}),('get_scene_info',{'root':'fixture'}),('execute_code',{})]:
            with self.subTest(n=n,a=a),self.assertRaises(PermissionError): validate_policy(n,a)
    def test_types_and_bounds(self):
        for n,a in [('look',{'max_size':True}),('look',{'views':['front','front']}),('look',{'mode':'camera','views':['front']}),('look',{'distance':float('nan')}),('look',{'mode':'frames','frames':[True,2]}),('get_scene_info',{'limit':151}),('get_scene_info',{'query':'a\n'}),('get_scene_info',{'fields':['arbitrary']}),('search_assets',{'source':'polyhaven','query':'x','limit':0})]:
            with self.subTest(n=n,a=a),self.assertRaises(PermissionError): validate_policy(n,a)
class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_reject_before_start(self):
        a,_=load_adapter()
        with self.assertRaises(PermissionError): await a.upstream('get_addon_status',{'update':True})
        a.stdio_client.assert_not_called()
        self.assertEqual(a.ADMISSION.pending,0)
