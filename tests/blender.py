"""Validate a Scene Lab glTF in a new, unsaved Blender background process."""
import bpy, sys, json
from pathlib import Path
from mathutils import Vector
assert bpy.app.background and '--factory-startup' in sys.argv and not bpy.data.filepath
path = Path(sys.argv[sys.argv.index('--') + 1]).resolve(strict=True)
model = json.loads(path.read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(path)) == {'FINISHED'}
objects = [o for o in bpy.context.scene.objects if o.type == 'MESH']
assert len(objects) == len(model['nodes']) == 27
expected = {n['name'] for n in model['nodes']}
assert {o.name for o in objects} == expected
points = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
span = [round(1000*(max(p[i] for p in points)-min(p[i] for p in points))) for i in range(3)]
assert span == [4700,5600,3440], span
post = bpy.data.objects['Gate_1_L_post']
post.location.x += 0.25
bpy.context.view_layer.update()
assert abs(post.location.x + 1.55) < 0.0001
assert abs(bpy.data.objects['Gate_2_L_post'].location.x + 1.8) < 0.0001
print('ORIGEN PASS', len(objects), 'mesh objects, XYZ bounds in mm', span, 'independent transform +250 mm')
