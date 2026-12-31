"""Render the website example from the actual Blender adapter, without a client or a queued job.
Use Blender in a new headless process. Refuses to replace an existing file.
"""
import sys
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
import bpy
from mathutils import Vector

if not (bpy.app.background and '--factory-startup' in sys.argv
        and '--disable-autoexec' in sys.argv and not bpy.data.filepath):
    raise RuntimeError('Start with a factory-default headless Blender process')
out=Path(sys.argv[sys.argv.index('--')+1])
if out.suffix!='.png' or not out.is_absolute() or out.exists() or out.is_symlink():
    raise ValueError('Provide a new absolute PNG destination')
sys.dont_write_bytecode=True
spec=spec_from_file_location('demo_adapter',Path(__file__).with_name('blender61.py'))
adapter=module_from_spec(spec)
spec.loader.exec_module(adapter)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
# Same expanded operations as box with copies=3, step_mm=[1500,0,0].
steps=[dict(op='box',id=name,position_mm=[x,0,500],rgb='b8ec72')
       for name,x in zip(['Module','Module_2','Module_3'],[-1500,0,1500])]
steps.append(dict(op='inspect',id='Module_3'))
result=adapter.run(bpy.context,dict(engine='blender',steps=steps))
assert result['created']==3 and result['width_mm']==1000 and result['x_mm']==1500
print('Origen V64 native adapter',result)
# The rest is a local studio lighting rig for the illustration only.
bpy.ops.mesh.primitive_plane_add(size=100)
floor=bpy.context.object
mat=bpy.data.materials.new('Studio floor')
mat.diffuse_color=(.017,.025,.025,1)
floor.data.materials.append(mat)
def point(o):
    o.rotation_euler=(Vector((0,0,.48))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(-4,-7,4.6))
scene.camera=bpy.context.object
scene.camera.data.type='ORTHO'
scene.camera.data.ortho_scale=5.4
point(scene.camera)
for xyz,energy,radius,rgb in [((3,-4,6),460,4,(1,.99,.89)),((-5,-1,3),90,3,(.54,.85,1)),((1,3,3),300,3,(.54,1,.76))]:
    bpy.ops.object.light_add(type='AREA',location=xyz)
    light=bpy.context.object
    light.data.energy=energy
    light.data.size=radius
    light.data.color=rgb
    point(light)
scene.world=bpy.data.worlds.new('Studio')
scene.world.color=(.07,.08,.08)
scene.render.engine='CYCLES'
scene.cycles.samples=48
scene.cycles.use_denoising=False
scene.render.resolution_x=1000
scene.render.resolution_y=560
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.use_stamp=False
scene.render.filepath=str(out)
bpy.ops.render.render(write_still=True)
