"""Offline simulation of experimental Unreal API calls. No native engine or external grants."""
import importlib.util,os,struct,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock,patch
root=Path(__file__).resolve().parents[1]/'Origen_V64/Core/editors'
sys.path.insert(0,str(root))
import character63 as ch
class Check(unittest.TestCase):
    def setUp(self):
        self.ue=u=MagicMock()
        self.engine=u.get_editor_subsystem.return_value
        u.EditorDialog.show_message.return_value=u.AppReturnType.YES
        u.MetaHumanCharacter=type('Character',(),{})
        u.StaticMesh=type('Mesh',(),{})
        u.SkeletalMesh=type('Other',(),{})
        self.assets=[u.MetaHumanCharacter(),u.StaticMesh()]
        self.assets[0].modify=lambda:None
        self.engine.get_face_landmarks.side_effect=[[NS(x=0,y=0,z=0)],[NS(x=0,y=0,z=1)]]
        self.engine.import_from_template.return_value=u.ImportErrorCode.SUCCESS
    def test_fit(self):
        r=ch.fit(self.ue,self.assets,lambda:None)
        self.assertEqual(r['status'],'applied')
        self.engine.commit_face_state.assert_called_once()
    def test_failed_fit(self):
        self.engine.import_from_template.return_value=self.ue.ImportErrorCode.FITTING_ERROR
        self.assertEqual(ch.fit(self.ue,self.assets,lambda:None)['status'],'uncertain')
        self.engine.commit_face_state.assert_not_called()
    def test_cancel(self):
        self.ue.EditorDialog.show_message.return_value=False
        self.assertEqual(ch.fit(self.ue,self.assets,lambda:None)['status'],'declined')
        self.engine.import_from_template.assert_not_called()
    def test_track(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.ue.Paths.convert_relative_path_to_full.return_value=tmp
            f=Path(tmp,'OrigenLab/Neutral.bmp');f.parent.mkdir()
            data=struct.pack('<2sIIIIiiHHI',b'BM',54+128**2*3,0,54,40,128,128,1,24,0)+bytes(20)+bytes([1,2,3])*128**2
            f.write_bytes(data)
            self.ue.Color=lambda **kw:tuple(kw.values())
            identity=MagicMock();identity.is_auto_rigging_in_progress.return_value=False
            identity.is_frame_tracking_pipeline_processing.return_value=False
            pose=identity.find_part_of_class.return_value.find_pose_by_type.return_value
            frame=MagicMock();frame.frame_contours_contain_active_data.return_value=False
            pose.get_editor_property.return_value=[frame]
            self.assertEqual(ch.track(self.ue,identity,lambda:None)['status'],'tracking_requested')
            self.assertEqual(identity.start_frame_tracking_pipeline.call_args.args[0][0],(3,2,1,255))
            frame.frame_contours_contain_active_data.return_value=True
            self.assertRaises(ValueError,ch.track,self.ue,identity,lambda:None)
            f.write_bytes(data[:54]);self.assertRaises(ValueError,ch.pixels,f)
    def test_manual_rig_gate(self):
        with patch.dict(sys.modules,{'unreal':self.ue}),patch.dict(os.environ,{'ORIGEN_EPIC_RIG':''}):
            import rig63
            self.assertEqual(rig63.run(),'disabled')
            self.engine.request_auto_rigging.assert_not_called()
            os.environ['ORIGEN_EPIC_RIG']='allow-service'
            self.engine.is_in_play_in_editor.return_value=False
            self.engine.get_current_level.return_value.get_path_name.return_value='/Game/OrigenLab/Test'
            self.ue.EditorUtilityLibrary.get_selected_assets.return_value=self.assets[:1]
            self.assets[0].get_path_name=lambda:'/Game/OrigenLab/Copy'
            self.ue.EditorDialog.show_message.side_effect=[self.ue.AppReturnType.YES,False,self.ue.AppReturnType.YES,self.ue.AppReturnType.YES]
            self.assertEqual(rig63.run(),'declined')
            self.engine.request_auto_rigging.assert_not_called()
            self.assertEqual(rig63.run(),'requested')
            self.engine.request_auto_rigging.assert_called_once()
unittest.main()
