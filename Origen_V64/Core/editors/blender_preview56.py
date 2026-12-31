"""Fixed local preview profile. Invoke only via review56.mjs on a fresh background instance."""
import bpy
from mathutils import Vector
import json,sys,math
from pathlib import Path
if not bpy.app.background:raise RuntimeError('Background only')
plan=json.loads(sys.argv[sys.argv.index('--')+1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=32
scene.cycles.max_bounces=3
scene.cycles.use_denoising=False
scene.cycles.device='CPU'
scene.cycles.seed=23
scene.render.resolution_x=scene.render.resolution_y=448
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.view_settings.view_transform='Standard'
scene.world=bpy.data.worlds.new('Review world')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(0.10,0.12,0.16,1)
d=plan['size_mm']/1000
if plan['shape']=='local_mesh':
    import hashlib
    geo=Path.cwd()/'geometry.json'
    if geo.is_symlink() or not geo.is_file() or geo.stat().st_size>8*1024*1024:raise ValueError('Invalid data')
    raw=geo.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sys.argv[sys.argv.index('--')+2]:raise ValueError('Changed geometry')
    content=json.loads(raw)
    vs=content['vertices']
    faces=content['faces']
    if not (3<=len(vs)<=50000 and 1<=len(faces)<=75000):raise ValueError('Mesh bounds')
    if not all(len(v)==3 and all(type(x) in (int,float) and abs(x)<=.500001 for x in v) for v in vs):raise ValueError('Vertex range')
    if not all(len(f) in (3,4) and len(set(f))==len(f) and all(type(i) is int and 0<=i<len(vs) for i in f) for f in faces):raise ValueError('Index range')
    mesh=bpy.data.meshes.new('Local geometry')
    mesh.from_pydata([tuple(x*d for x in v) for v in vs],[],faces)
    if mesh.validate() or not len(mesh.polygons):raise ValueError('Mesh needs repair')
    mesh.update()
    obj=bpy.data.objects.new('Preview',mesh)
    scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
elif plan['shape']=='sphere':
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=d/2)
    bpy.ops.object.shade_smooth()
else:
    bpy.ops.mesh.primitive_cube_add(size=d)
    bevel=bpy.context.object.modifiers.new('Edge radius','BEVEL')
    bevel.width=d*.045
    bevel.segments=5
obj=bpy.context.object
obj.name='Origen Preview'
mat=bpy.data.materials.new('Reviewed color')
mat.use_nodes=True
def linear(v):
    x=v/255
    return x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4
rgb=tuple(map(linear,bytes.fromhex(plan['color'])))+(1,)
mat.diffuse_color=rgb
shader=mat.node_tree.nodes.get('Principled BSDF')
shader.inputs['Base Color'].default_value=rgb
shader.inputs['Roughness'].default_value=.51
obj.data.materials.append(mat)
for pos,energy in [((-2,-3,4),370),((1,2,2),100)]:
    bpy.ops.object.light_add(type='AREA',location=Vector(pos)*d)
    light=bpy.context.object
    light.data.energy=energy*d*d
    light.data.size=2*d
    light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=Vector((2.5,-4,2.6))*d)
camera=bpy.context.object
camera.rotation_euler=(-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO'
camera.data.ortho_scale=d*1.98
camera.data.clip_start=d*.01
scene.camera=camera
scene.render.filepath=str(Path.cwd()/'preview.png')
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(Path.cwd()/'preview.blend'),compress=True)
