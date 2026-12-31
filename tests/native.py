"""Fixture invoked by tests/full.mjs with an empty home and disposable Blender scene."""
import bpy, importlib.util, sys
from pathlib import Path
from mathutils import Vector
assert bpy.app.background and '--factory-startup' in sys.argv and not bpy.data.filepath
sys.dont_write_bytecode=True
root = Path.home() / 'OrigenMCP-V64' / 'Core'
assert root.is_dir() and (Path.home() / 'origen-test-only').is_file()
spec=importlib.util.spec_from_file_location('origen_test',root/'editors'/'blender61.py')
adapter=importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
bpy.ops.wm.read_factory_settings(use_empty=True)
link=adapter.connect()
plan, _=link.claim('blender')
link.check()
result=adapter.run(bpy.context,plan,verify=link.check)
assert result['created']==27 and result['inspected']==1 and result['warnings']==0
points=[obj.matrix_world @ Vector(c) for obj in bpy.context.scene.objects for c in obj.bound_box]
span=[round(1000*(max(p[i] for p in points)-min(p[i] for p in points))) for i in range(3)]
assert span==[4700,5600,3440], span
link.finish(**result)
print('ORIGEN PASS 27 native objects, XYZ bounds in mm',span,'deck inspected, no warnings')

# Optional image of the already measured result. Only the presentation rig
# and a ground plane are added. Do not change the 27 imported meshes.
if '--render' in sys.argv:
    target=Path.home()/'transit.png'
    assert not target.exists()
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new('Studio')
    scene.world.color=(.06,.07,.10)
    bpy.ops.mesh.primitive_plane_add(size=200)
    ground=bpy.context.object
    mat=bpy.data.materials.new('Ground')
    mat.diffuse_color=(.023,.027,.034,1)
    ground.data.materials.append(mat)
    def aim(o,focus=(0,0,1.45)):
        o.rotation_euler=(Vector(focus)-o.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add(location=(5.2,-10,6.9))
    scene.camera=bpy.context.object
    scene.camera.data.type='ORTHO'
    scene.camera.data.ortho_scale=9.65
    aim(scene.camera)
    for location,power,size,color in [
        ((-4,-6,8),1200,4,(1,.96,.92)),((6,-2,5),840,5,(.69,.81,1)),
        ((-4,5,6),1700,4,(1,.66,.42)),((0,1,8),520,4,(1,1,1))]:
        bpy.ops.object.light_add(type='AREA',location=location)
        lamp=bpy.context.object
        lamp.data.energy=power
        lamp.data.size=size
        lamp.data.color=color
        aim(lamp)
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=24
    scene.cycles.use_denoising=False
    scene.render.resolution_x=1000
    scene.render.resolution_y=820
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.filepath=str(target)
    bpy.ops.render.render(write_still=True)
