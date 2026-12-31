"""Run locally from Unreal Editor in a disposable test level. Requires editor Python support."""
from pathlib import Path
import hashlib, json, re, time
import unreal
def sha(data): return hashlib.sha256(data).hexdigest()
def read_plan(file):
    if not file.is_file() or file.is_symlink() or file.stat().st_size>512:raise ValueError('Missing local plan')
    data=file.read_bytes()
    p=json.loads(data)
    if (type(p) is not dict or set(p)!={'engine','shape','color','size_mm','job'} or p['engine']!='unreal'
        or not re.fullmatch('[a-f0-9]{32}',p['job']) or p['shape'] not in ('cube','sphere') or type(p['size_mm']) is not int or not 50<=p['size_mm']<=5000
        or not re.fullmatch('[0-9a-f]{6}',p['color']) or data!=json.dumps(p,sort_keys=True,separators=(',',':')).encode()):
        raise ValueError('Invalid reviewed Unreal plan')
    return p,sha(data)
def confirm(text):
    return unreal.EditorDialog.show_message('Origen V56 local review',text,unreal.AppMsgType.YES_NO,unreal.AppReturnType.NO)==unreal.AppReturnType.YES
def run():
    folder=Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()))
    source=folder/'OrigenPreview.json'
    p,pin=read_plan(source)
    if not confirm(f"{pin}\n{p['shape']} {p['size_mm']} mm. Check plan hash. Use only a disposable empty level. Create a transient default-material preview?"):return
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    editor=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    label='Origen V56 '+pin[:12]
    if any(a.get_actor_label()==label for a in actors.get_all_level_actors()):raise ValueError('Preview already exists')
    size=p['size_mm']/10.0
    mesh=unreal.load_asset('/Engine/BasicShapes/'+p['shape'].title())
    if not mesh:raise RuntimeError('Basic mesh unavailable')
    initial=editor.get_level_viewport_camera_info()
    if not initial or len(initial)!=2:raise ValueError('Open a perspective level viewport first')
    previous=actors.get_selected_level_actors()
    output=folder/('OrigenV56-'+pin[:12]+'-'+str(time.time_ns()))
    output.mkdir()
    png=output/'capture.png'
    actor=actors.spawn_actor_from_object(mesh,unreal.Vector(0,0,size/2),transient=True)
    if not actor:raise RuntimeError('Could not create preview')
    handle=None
    finished=False
    def cleanup():
        nonlocal finished
        if finished:return
        finished=True
        try:
            if handle is not None:unreal.unregister_slate_post_tick_callback(handle)
        finally:
            try:
                if not actors.destroy_actor(actor):unreal.log_warning('Discard the disposable level. Preview removal was not confirmed.')
            finally:
                try:editor.set_level_viewport_camera_info(*initial)
                finally:actors.set_selected_level_actors(previous)
    try:
        actor.set_actor_label(label)
        actor.set_actor_scale3d(unreal.Vector(*([size/100.0]*3)))
        camera=unreal.Vector(-1.8*size,-1.4*size,1.35*size)
        rotation=unreal.MathLibrary.find_look_at_rotation(camera,unreal.Vector(0,0,size/2))
        editor.set_level_viewport_camera_info(camera,rotation)
        actors.set_selected_level_actors([])
        if not confirm('Capture the viewport locally? Other visible objects can appear. Check the image locally before release.'):
            cleanup();return
        task=unreal.AutomationLibrary.take_high_res_screenshot(512,512,str(png),delay=0.6,force_game_view=True)
        if not task or not task.is_valid_task():raise RuntimeError('Capture not queued')
        deadline=time.monotonic()+40
        def tick(dt):
            if finished:return
            try:
                if time.monotonic()>deadline:raise TimeoutError()
                if not task.is_task_done() or not png.is_file():return
                if png.is_symlink() or png.stat().st_size>4194304 or read_plan(source)[1]!=pin:raise ValueError()
                data=png.read_bytes()
                if not data.startswith(b'\x89PNG\r\n\x1a\n') or not data.endswith(b'IEND\xaeB\x60\x82'):return
                payload=dict(job=p['job'],engine='unreal',shape=p['shape'],size_mm=p['size_mm'],plan_sha256=pin,png_sha256=sha(data))
                with (output/'capture.json').open('x',encoding='ascii') as f:json.dump(payload,f)
                unreal.log('Reopen REVIEW.cmd and select the same job. Paste this local output folder: '+str(output))
            except Exception:
                unreal.log_error('Capture incomplete. Inspect the disposable level and discard without saving.')
            cleanup()
        handle=unreal.register_slate_post_tick_callback(tick)
    except Exception:
        cleanup()
        raise
if __name__=='__main__':run()
