"""Run from Unreal Editor's local Python menu in a disposable empty map only."""
import hashlib
import json
from pathlib import Path
import re
import unreal

def preview():
    plan=Path(unreal.Paths.project_saved_dir())/'OrigenPreview.json'
    if plan.is_symlink() or not plan.is_file() or plan.stat().st_size>512:
        raise ValueError('Place a reviewed plan in Saved/OrigenPreview.json')
    data=plan.read_bytes()
    p=json.loads(data)
    if (type(p) is not dict or set(p)!={'engine','shape','color','size_mm'} or p['engine']!='unreal'
        or p['shape'] not in ('cube','sphere') or type(p['size_mm']) is not int
        or not 50<=p['size_mm']<=5000 or not re.fullmatch('[0-9a-f]{6}',p['color'])
        or json.dumps(p,sort_keys=True,separators=(',',':')).encode()!=data):
        raise ValueError('Invalid Unreal preview plan')
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    label='Origen Preview '+hashlib.sha256(data).hexdigest()[:8]
    if any(a.get_actor_label()==label for a in actors.get_all_level_actors()):
        raise ValueError('Preview already present')
    answer=unreal.EditorDialog.show_message('Check approved SHA256',
        f"{hashlib.sha256(data).hexdigest()}\nTransient {p['shape']}, {p['size_mm']} mm, default material. Continue only in a disposable map?",
        unreal.AppMsgType.YES_NO,unreal.AppReturnType.NO)
    if answer!=unreal.AppReturnType.YES:return
    mesh=unreal.load_asset('/Engine/BasicShapes/'+p['shape'].title())
    if not mesh:raise RuntimeError('Basic shape unavailable')
    with unreal.ScopedEditorTransaction('Origen transient preview'):
        actor=actors.spawn_actor_from_object(mesh,unreal.Vector(0,0,p['size_mm']/20.0),transient=True)
        if not actor:raise RuntimeError('Preview spawn failed')
        try:
            actor.set_actor_label(label)
            actor.set_actor_scale3d(unreal.Vector(*([p['size_mm']/1000.0]*3)))
            actors.set_selected_level_actors([actor])
        except Exception:
            actors.destroy_actor(actor)
            raise

if __name__=='__main__':preview()
