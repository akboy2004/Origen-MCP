"""Unreal Engine 5.7 experimental Python bridge for local character work.
No project paths or image bytes accepted over MCP. Use duplicate scratch assets only.
"""
from pathlib import Path
import struct
import math
import stat

def require(ok):
    if not ok: raise ValueError('Check duplicate, matching frame image, active selection and plugin state.')

def pixels(file):
    """Bounded 24-bit BI_RGB input, normalized to top-down RGBA."""
    info=file.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_size<=4*1024*1024)
    require(file.resolve()==file)
    data=file.read_bytes()
    require(54<=len(data)==info.st_size and data[:2]==b'BM')
    length,_,offset=struct.unpack_from('<III',data,2)
    header,w,h,planes,bpp,mode=struct.unpack_from('<IiiHHI',data,14)
    require(header==40 and offset==54 and planes==1 and bpp==24 and mode==0)
    require(128<=w<=1280 and 128<=abs(h)<=1280 and w*abs(h)<=1048576)
    stride=(w*3+3)&~3
    require(length==len(data)==54+abs(h)*stride)
    def rows():
        for y in range(abs(h)):
            i=54+stride*(y if h<0 else h-1-y)
            for b,g,r in struct.iter_unpack('BBB',data[i:i+w*3]):
                yield r,g,b,255
    return w,abs(h),rows()

def track(ue,identity,check):
    if not callable(getattr(identity,'start_frame_tracking_pipeline',None)):
        return dict(status='unsupported')
    require(not identity.is_auto_rigging_in_progress() and not identity.is_frame_tracking_pipeline_processing())
    face=identity.find_part_of_class(ue.MetaHumanIdentityFace)
    require(face)
    pose=face.find_pose_by_type(ue.IdentityPoseType.NEUTRAL)
    require(pose and pose.is_capture_data_valid())
    frames=list(pose.get_editor_property('promoted_frames'))
    require(len(frames)==1 and frames[0].can_track())
    frame=frames[0]
    require(not frame.frame_contours_contain_active_data())
    saved=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())).resolve(strict=True)
    folder=saved/'OrigenLab'
    require(folder.resolve()==folder)
    w,h,rgba=pixels(folder/'Neutral.bmp')
    if ue.EditorDialog.show_message('Origen | Track neutral frame',
        f'Check this is a duplicate Identity. Does Saved/OrigenLab/Neutral.bmp ({w} x {h}) exactly match the one promoted neutral frame? Start local tracking now?',
        ue.AppMsgType.YES_NO)!=ue.AppReturnType.YES:
        return dict(status='declined')
    colors=[ue.Color(r=r,g=g,b=b,a=a) for r,g,b,a in rgba]
    check()
    require(not identity.is_frame_tracking_pipeline_processing() and not identity.is_auto_rigging_in_progress())
    require(face.find_pose_by_type(ue.IdentityPoseType.NEUTRAL)==pose and
            list(pose.get_editor_property('promoted_frames'))==frames and frame.can_track() and
            not frame.frame_contours_contain_active_data())
    try:
        identity.start_frame_tracking_pipeline(colors,w,h,'',pose,frame,True)
        # An asynchronous submission is never proof of a completed solve.
        return dict(status='tracking_requested',warnings=1)
    except Exception:
        return dict(status='uncertain',warnings=1)

def fit(ue,assets,check):
    types=('MetaHumanCharacterEditorSubsystem','MetaHumanCharacter','ImportFromTemplateParams','ImportErrorCode')
    if not all(hasattr(ue,t) for t in types):return dict(status='unsupported')
    characters=[item for item in assets if isinstance(item,ue.MetaHumanCharacter)]
    meshes=[item for item in assets if isinstance(item,(ue.StaticMesh,ue.SkeletalMesh))]
    require(len(assets)==2 and len(characters)==len(meshes)==1)
    obj,source=characters[0],meshes[0]
    api=ue.get_editor_subsystem(ue.MetaHumanCharacterEditorSubsystem)
    if not callable(getattr(api,'import_from_template',None)):return dict(status='unsupported')
    require(api.is_object_added_for_editing(obj))
    if ue.EditorDialog.show_message('Origen | Template fit',
        'Confirm the open scratch character is a duplicate. Fit its face to this matching MetaHuman head template by vertex order? Review eyes and teeth manually. No save or auto-rig.',
        ue.AppMsgType.YES_NO)!=ue.AppReturnType.YES:
        return dict(status='declined')
    params=ue.ImportFromTemplateParams(match_vertices_by_u_vs=False,use_eye_meshes=False,use_teeth_mesh=False)
    before=list(api.get_face_landmarks(obj))
    require(0<len(before)<=4096)
    check()
    require(api.is_object_added_for_editing(obj))
    try:
        with ue.ScopedEditorTransaction('Origen fit duplicate face') as tx:
            obj.modify()
            code=api.import_from_template(obj,source,None,None,None,params)
            if code!=ue.ImportErrorCode.SUCCESS:return dict(status='uncertain',warnings=1)
            after=list(api.get_face_landmarks(obj))
            require(len(before)==len(after))
            delta=[math.dist((a.x,a.y,a.z),(b.x,b.y,b.z)) for a,b in zip(before,after)]
            require(all(math.isfinite(n) and n<1000 for n in delta))
            api.commit_face_state(obj)
            return dict(status='applied',changed=1,matched=len(after),warnings=int(max(delta)<0.0001))
    except Exception:
        return dict(status='uncertain',warnings=1)
