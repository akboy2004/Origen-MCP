import unittest,sys,types,json,hashlib,importlib.util,tempfile
from pathlib import Path
from unittest.mock import patch,MagicMock
from owner56 import evaluate
from studio import encode,validate
ROOT=Path(__file__).resolve().parent
def load_script(name,ue):
    spec=importlib.util.spec_from_file_location(name,ROOT/'editors'/(name+'.py'))
    mod=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,unreal=ue):spec.loader.exec_module(mod)
    return mod
class Check(unittest.TestCase):
    def test_owner_private(self):
        settings={'ORIGEN_PUBLIC_URL':'https://example.org','ORIGEN_ALLOWED_USER':'owner-fixture','ORIGEN_ALLOWED_USER_ID':'17','ORIGEN_GITHUB_CLIENT_SECRET':'PRIVATE_EXAMPLE'}
        never=MagicMock(side_effect=RuntimeError())
        r=evaluate({'checks':{}},settings,anonymous=never,discovery=never)
        self.assertFalse(r['preflight_ok']);self.assertFalse(r['provider_login_verified'])
        for s in ('PRIVATE_EXAMPLE','owner-fixture','example.org'):self.assertNotIn(s,json.dumps(r))
        never.assert_not_called()
    def test_owner_offline(self):
        r=evaluate({'checks':{}},{},probe=True,anonymous=lambda *a,**kw:dict(status=None,anonymous_denied=False))
        self.assertIn('no_local_listener',r['missing']);self.assertFalse(r['preflight_ok'])
    def test_metadata_mismatch(self):
        query=MagicMock(return_value={'metadata_gate_passed':False})
        r=evaluate({'checks':{}},{'ORIGEN_PUBLIC_URL':'https://example.org'},probe=True,anonymous=lambda *a,**kw:dict(status=401,anonymous_denied=True),discovery=query)
        query.assert_called_once_with('https://example.org/mcp','https://example.org','http://127.0.0.1:8767/mcp')
        self.assertFalse(r['diagnostics']['discovery_match']);self.assertFalse(r['mfa_verified'])
    def test_invalid_origin_does_not_probe_discovered_urls(self):
        query=MagicMock()
        r=evaluate({'checks':{}},{'ORIGEN_PUBLIC_URL':'https://user:bad@host.invalid/'},probe=True,anonymous=lambda *a,**kw:dict(status=403,anonymous_denied=True),discovery=query)
        query.assert_not_called();self.assertIn('expected_origin',r['missing'])
class Unreal(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.dir=Path(temp.name)
        self.plan=self.dir/'OrigenPreview.json'
        plan=json.loads(encode(validate('unreal','sphere','abcdef',500)))
        plan['job']='a'*32
        self.plan.write_text(json.dumps(plan,sort_keys=True,separators=(',',':')),encoding='ascii')
        ue=self.ue=MagicMock()
        ue.Paths.convert_relative_path_to_full.return_value=str(self.dir)
        ue.EditorDialog.show_message.return_value=ue.AppReturnType.YES
        self.actors=MagicMock();self.editor=MagicMock()
        self.editor.get_level_viewport_camera_info.return_value=('loc','rot')
        ue.get_editor_subsystem.side_effect=lambda arg:self.actors if arg is ue.EditorActorSubsystem else self.editor
        self.actors.get_all_level_actors.return_value=[]
        self.actors.get_selected_level_actors.return_value=['old']
        self.script=load_script('unreal_capture56',ue)
    def test_decline(self):
        self.ue.EditorDialog.show_message.return_value=self.ue.AppReturnType.NO
        self.script.run();self.actors.spawn_actor_from_object.assert_not_called()
    def test_reject_unreviewed(self):
        for value in ('{}','{"engine":"unity"}',self.plan.read_text()+'\n'):
            self.plan.write_text(value)
            with self.assertRaises(ValueError):self.script.run()
        self.actors.spawn_actor_from_object.assert_not_called()
    def test_cleanup_on_failure(self):
        self.ue.AutomationLibrary.take_high_res_screenshot.return_value=None
        with self.assertRaises(RuntimeError):self.script.run()
        self.actors.destroy_actor.assert_called_once()
        self.editor.set_level_viewport_camera_info.assert_called_with('loc','rot')
        self.actors.set_selected_level_actors.assert_called_with(['old'])
    def test_transient_restore_and_receipt(self):
        self.script.run()
        self.assertTrue(self.actors.spawn_actor_from_object.call_args.kwargs['transient'])
        callback=self.ue.register_slate_post_tick_callback.call_args.args[0]
        callback(.1)
        self.actors.destroy_actor.assert_not_called()
        path=next(self.dir.glob('OrigenV56-*'))
        data=(ROOT/'evidence/V55/capture.png').read_bytes()
        (path/'capture.png').write_bytes(data)
        callback(.2);callback(.3)
        receipt=json.loads((path/'capture.json').read_text())
        self.assertEqual(receipt['job'],'a'*32)
        self.assertEqual(receipt['png_sha256'],hashlib.sha256(data).hexdigest())
        self.assertEqual(receipt['plan_sha256'],hashlib.sha256(self.plan.read_bytes()).hexdigest())
        self.actors.destroy_actor.assert_called_once()
        self.ue.unregister_slate_post_tick_callback.assert_called_once()
    def test_changed_plan(self):
        self.script.run()
        path=next(self.dir.glob('OrigenV56-*'))
        (path/'capture.png').write_bytes((ROOT/'evidence/V55/capture.png').read_bytes())
        self.plan.write_text('{}')
        self.ue.register_slate_post_tick_callback.call_args.args[0](0.1)
        self.assertFalse((path/'capture.json').exists())
        self.actors.destroy_actor.assert_called_once()
    def test_read_only_head_mesh(self):
        self.ue.StaticMesh=type('StaticMesh',(),{'get_editor_property':lambda self,key:[1,2]})
        self.ue.EditorUtilityLibrary.get_selected_assets.return_value=[self.ue.StaticMesh()]
        self.editor.get_lod_count.return_value=2
        self.editor.get_number_verts.side_effect=[12500,8000]
        r=load_script('metahuman_check56',self.ue).inspect()
        self.assertEqual(r['vertices'],[12500,8000])
        self.assertFalse(r['identity_created'] or r['upload_started'] or r['fit_verified'])
        self.ue.EditorUtilityLibrary.get_selected_assets.return_value=[]
        with self.assertRaises(ValueError):load_script('metahuman_check56',self.ue).inspect()
