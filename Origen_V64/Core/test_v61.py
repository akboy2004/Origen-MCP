"""Offline registration, owner bridge, Unreal and identity fixtures. Never contacts a provider."""
import hashlib,os,shutil,subprocess,sys,time,types,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock,Mock
import importlib.util
from gateway_v61 import local_rpc, register

def fixture(api):
    spec=importlib.util.spec_from_file_location('adapter61',Path(__file__).parent/'editors/unreal61.py')
    m=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{'unreal':api}):spec.loader.exec_module(m)
    return m

class Character(unittest.TestCase):
    def setUp(self):
        self.api=MagicMock()
        self.api.MetaHumanIdentity=Mock
        self.api.IdentityPoseType.NEUTRAL='NEUTRAL'
        self.api.EditorDialog.show_message.return_value=self.api.AppReturnType.YES
        self.m=fixture(self.api)
        self.api.StaticMesh=type("Mesh",(),{})
        self.api.load_asset.return_value=self.api.StaticMesh()
        self.api.Name=str
        self.api.Vector=lambda x,y,z:types.SimpleNamespace(x=x,y=y,z=z)
        self.api.Rotator.return_value.get_axes.return_value=[self.api.Vector(1,0,0)]*3
        self.api.ScopedSlowTask.return_value.__enter__.return_value.should_cancel.return_value=False
        editor=self.api.get_editor_subsystem.return_value
        editor.is_in_play_in_editor.return_value=False
        editor.get_editor_world.return_value.get_path_name.return_value='/Game/OrigenLab/Scene'
        self.level=editor.get_current_level.return_value
        self.level.get_path_name.return_value='/Game/OrigenLab/Scene.PersistentLevel'
        self.identity=Mock()
        self.identity.is_auto_rigging_in_progress.return_value=False
        self.identity.get_path_name.return_value='/Game/OrigenLab/Test.Test'
        self.identity.is_frame_tracking_pipeline_processing.return_value=False
        self.face=self.identity.find_part_of_class.return_value
        self.pose=Mock()
        self.frame=Mock()
        self.frame.get_editor_property.side_effect={'use_to_solve':True,'is_head_alignment_set':True}.__getitem__
        self.frame.frame_contours_contain_active_data.return_value=True
        self.pose.is_capture_data_valid.return_value=True
        self.pose.get_editor_property.side_effect={'pose_type':'NEUTRAL','promoted_frames':[self.frame]}.__getitem__
        self.face.get_poses.return_value=[self.pose]
        self.face.get_editor_property.side_effect={'poses':[self.pose],'is_conformed':True}.__getitem__
        self.face.conform.return_value=self.api.IdentityErrorCode.NONE
    def level_actor(self,a):
        a.get_level.return_value=self.level
        a.get_class.return_value=self.api.StaticMeshActor.static_class()
        a.get_attach_parent_actor.return_value=None
        a.get_attached_actors.return_value=[]
        a.get_editor_property.return_value=['Origen61']
        a.get_actor_location.return_value=self.api.Vector(0,0,0)
        a.get_actor_scale3d.return_value=self.api.Vector(1,1,1)
        a.get_actor_rotation.return_value=self.api.Rotator.return_value
        a.set_actor_label.side_effect=lambda name:setattr(a.get_actor_label,'return_value',name)
    def test_identity_progress_never_resolves_a_conformed_face(self):
        data=self.m.identity_progress(self.identity,True,lambda:None)
        self.assertEqual((data['next_stage'],data['aligned']),('inspect_fit',1))
        self.face.conform.assert_not_called()
    def test_identity_progress_waits_for_track(self):
        self.identity.is_frame_tracking_pipeline_processing.return_value=True
        self.assertEqual(self.m.identity_progress(self.identity,True,lambda:None)['next_stage'],'wait')
        self.face.conform.assert_not_called()
    def test_identity_advance_one_local_stage_with_dialog(self):
        self.face.get_editor_property.side_effect={'is_conformed':False}.__getitem__
        info=self.m.identity_progress(self.identity,False,lambda:None)
        self.assertEqual(info['next_stage'],'conform_identity')
        self.face.conform.assert_not_called()
        self.api.EditorDialog.show_message.return_value=self.api.AppReturnType.NO
        self.assertEqual(self.m.identity_progress(self.identity,True,lambda:None)['status'],'declined')
        self.face.conform.assert_not_called()
        self.api.EditorDialog.show_message.return_value=self.api.AppReturnType.YES
        def done():
            self.face.get_editor_property.side_effect={'is_conformed':True}.__getitem__
            return self.api.IdentityErrorCode.NONE
        self.face.conform.side_effect=done
        self.assertEqual(self.m.identity_progress(self.identity,True,lambda:None)['status'],'applied')
        self.face.conform.assert_called_once()
    def test_identity_incomplete_frame_cannot_advance(self):
        self.face.get_editor_property.side_effect={'is_conformed':False}.__getitem__
        self.frame.frame_contours_contain_active_data.return_value=False
        self.frame.can_track.return_value=False
        self.assertEqual(self.m.identity_progress(self.identity,True,lambda:None)['next_stage'],'review_frames')
        self.face.conform.assert_not_called()
    def test_conform(self):
        self.assertEqual(self.m.conform(self.identity)['status'],'applied')
        self.face.conform.assert_called_once_with()
    def test_decline(self):
        self.api.EditorDialog.show_message.return_value='NO'
        self.assertEqual(self.m.conform(self.identity)['status'],'declined')
        self.face.conform.assert_not_called()
    def test_real_level_excluded(self):
        self.identity.get_path_name.return_value='/Game/Main/Level'
        with self.assertRaises(ValueError):self.m.conform(self.identity)
        self.face.conform.assert_not_called()
    def test_neutral_required(self):
        self.pose.get_editor_property.side_effect={'pose_type':'NEUTRAL','promoted_frames':[]}.__getitem__
        with self.assertRaises(ValueError):self.m.conform(self.identity)
        self.face.conform.assert_not_called()
    def test_bad_solver(self):
        self.face.conform.return_value='FAIL'
        self.assertEqual(self.m.conform(self.identity)['status'],'uncertain')
    def test_lod_and_morph(self):
        a=Mock();self.level_actor(a);a.get_path_name.return_value='/Game/OrigenLab/Scene.Subject'
        actor=Mock();actor.get_selected_level_actors.return_value=[a]
        c=Mock();a.get_components_by_class.return_value=[c]
        c.get_num_bones.return_value=106;c.get_num_materials.return_value=4;c.get_num_lods.return_value=5
        c.get_skeletal_mesh_asset.return_value.get_all_morph_target_names.return_value=['JawOpen']
        c.get_forced_lod.return_value=0
        c.get_morph_target.return_value=0.
        c.set_forced_lod.side_effect=lambda value:setattr(c.get_forced_lod,'return_value',value)
        c.set_morph_target.side_effect=lambda name,value:setattr(c.get_morph_target,'return_value',value)
        self.assertEqual(self.m.character(dict(action='rig_report'),actor)['bones'],106)
        self.m.character(dict(action='preview_lod',lod=2),actor)
        c.set_forced_lod.assert_called_once_with(2)
        self.m.character(dict(action='preview_morph',name='JawOpen',weight_percent=42),actor)
        c.set_morph_target.assert_called_once_with('JawOpen',.42)
        with self.assertRaises(ValueError):self.m.character(dict(action='preview_morph',name='Missing',weight_percent=42),actor)
    def test_unreal_rollback(self):
        a=Mock();self.level_actor(a);a.get_path_name.return_value='/Game/OrigenLab/Scene.Box'
        act=Mock();act.get_all_level_actors.return_value=[];act.get_selected_level_actors.return_value=[];act.spawn_actor_from_object.return_value=a
        p={'steps':[dict(op='box',id='X')]*2}
        with self.assertRaises(ValueError):self.m.scene(p,act)
        act.destroy_actor.assert_called_once_with(a)
    def test_unreal_paint(self):
        a=Mock();self.level_actor(a);a.get_actor_label.return_value='OG61_Wall'
        a.get_path_name.return_value='/Game/OrigenLab/Wall'
        mat=Mock();self.api.MaterialInterface=Mock
        self.api.EditorUtilityLibrary.get_selected_assets.return_value=[mat]
        c=a.get_component_by_class.return_value;c.get_num_materials.return_value=1
        c.get_material.return_value=mat;c.get_editor_property.side_effect=[[],[mat]]
        actor=Mock();actor.get_all_level_actors.return_value=[a];actor.get_selected_level_actors.return_value=[]
        self.assertEqual(self.m.scene(dict(steps=[dict(op='paint',id='Wall')]),actor)['changed'],1)
        c.set_material.assert_called_once_with(0,mat)
    def test_conform_stale(self):
        with self.assertRaises(ValueError):
            self.m.conform(self.identity,Mock(side_effect=ValueError()))
        self.face.conform.assert_not_called()
    def test_unreal_spawn(self):
        act=Mock();act.get_all_level_actors.return_value=[];act.get_selected_level_actors.return_value=[];self.level_actor(act.spawn_actor_from_object.return_value)
        act.spawn_actor_from_object.return_value.get_path_name.return_value='/Game/OrigenLab/Scene.Box'
        self.assertEqual(self.m.scene({'steps':[dict(op='sphere',id='Ball')]},act)['created'],1)

class OwnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_scoped_tickets(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d).resolve()
            node=Path(shutil.which('node')).resolve()
            target=home/'OrigenMCP-V64/Queue'
            target.mkdir(mode=0o700,parents=True)
            code="import {Studio} from './studio61.mjs';new Studio(process.argv[1],{create:true}).close()"
            subprocess.run([node,'--input-type=module','-e',code,str(target)],check=True,cwd=Path(__file__).parent)
            env={'ORIGEN_NODE_PATH':str(node),'HOME':str(home),'LOCALAPPDATA':str(home),'ORIGEN_NODE_SHA256':hashlib.sha256(node.read_bytes()).hexdigest()}
            until=time.time()+300
            check=lambda:(('issuer','100','fixture'),until)
            other=lambda:(('issuer','100','different'),until)
            with patch.dict(os.environ,env):
                r=await local_rpc(check,'origen_scene_request',dict(engine='unity',steps=[dict(op='box',id='Study')]))
                self.assertEqual(r['state'],'pending')
                key=dict(ticket=r['ticket'])
                with self.assertRaises(ValueError):await local_rpc(other,'origen_studio_status',key)
                with self.assertRaises(ValueError):await local_rpc(check,'origen_editor_catalog',{})
                out=await local_rpc(check,'origen_studio_cancel',key)
                self.assertEqual(out['state'],'cancelled')
    async def test_missing_owner(self):
        with self.assertRaises(PermissionError):
            await local_rpc(Mock(side_effect=PermissionError()),'origen_studio_status',{})
    async def test_no_admin_rpc(self):
        tools={}
        class MCP:
            def tool(self,**kw):
                return lambda f:tools.setdefault(f.__name__,f)
        with patch.dict(sys.modules,{'mcp.types':types.SimpleNamespace(ToolAnnotations=Mock())}):register(MCP(),Mock())
        self.assertEqual(set(tools),{'origen_scene_request','origen_metahuman_request','origen_studio_status',
            'origen_studio_collect','origen_studio_cancel','origen_studio_capabilities'})
if __name__=='__main__':unittest.main()

