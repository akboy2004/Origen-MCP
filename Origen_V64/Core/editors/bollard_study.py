"""Blender-only worker for the isolated V55 dimensional study. Never opens a project."""
import bpy, sys, json, math, hashlib
from pathlib import Path
from mathutils import Vector

if not bpy.app.background or '--' not in sys.argv:
    raise RuntimeError('Run with fit_bollard.py in a fresh background instance')
plan=json.loads(sys.argv[sys.argv.index('--')+1])
if set(plan)!={'height','diameter','band','hero'} or type(plan['hero']) is not bool:
    raise ValueError('Invalid plan')
for key,lo,hi in [('height',550,1150),('diameter',95,230),('band',32,96)]:
    if type(plan[key]) is not int or not lo<=plan[key]<=hi:raise ValueError('Dimensions outside profile')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=12
scene.cycles.max_bounces=3
scene.cycles.device='CPU'
scene.cycles.use_denoising=False
scene.cycles.seed=49
scene.render.resolution_x=scene.render.resolution_y=512
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.render.film_transparent=True
scene.render.use_stamp_filename=False
scene.view_settings.view_transform='Standard'
scene.world=bpy.data.worlds.new('Overcast sky')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.30,.37,.46,1)
def material(name,color,rough,metal=0):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    mat.diffuse_color=(*color,1)
    return mat
paint=material('Vermilion enamel',(.63,.074,.016),.34,.12)
tape=material('White safety band',(.81,.83,.84),.38,.10)
rubber=material('Vulcanised foot',(.018,.023,.03),.72)
steel=material('Galvanised collar',(.31,.36,.4),.32,.8)
def cylinder(name,radius,bottom,top,mat,bevel=.002,n=96,x=0,y=0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=radius,depth=top-bottom,location=(x,y,(top+bottom)/2))
    obj=bpy.context.object
    obj.name=name
    obj.data.materials.append(mat)
    for face in obj.data.polygons:face.use_smooth=abs(face.normal.z)<.01
    mod=obj.modifiers.new('Rolled edge','BEVEL')
    mod.width=bevel
    mod.segments=5
    obj.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return obj
h=plan['height']/1000
r=plan['diameter']/2000
b=plan['band']/1000
cylinder('Anchor foot',r+.052,0,.035,rubber,.008)
cylinder('Foot collar',r+.014,.030,.084,steel,.005)
cylinder('Upright',r,.070,h-.016,paint,.005)
cylinder('Crown seam',r+.001,h-.022,h-.016,rubber,.001)
cylinder('Cap',r+.002,h-.016,h,paint,.007)
for i,z in enumerate([h-.075,h-.205]):
    cylinder('Band '+str(i+1),r+.0015,z-b,z,tape,.001)
for n in range(6):
    a=math.tau*n/6
    x,y=(r+.031)*math.cos(a),(r+.031)*math.sin(a)
    cylinder('Washer '+str(n+1),.011,.035,.038,steel,.0007,32,x,y)
    cylinder('Bolt '+str(n+1),.008,.038,.048,steel,.0008,6,x,y)
target=Vector((0,0,.625))
for xyz,power,size in [((-1.4,-2.3,2.5),120,2.1),((1.5,.8,1.85),165,1.35),((.8,-2.1,1.0),36,1.0)]:
    bpy.ops.object.light_add(type='AREA',location=xyz)
    light=bpy.context.object
    light.data.energy=power
    light.data.size=size
    light.rotation_euler=(target-light.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(0,-3,.625))
cam=scene.camera=bpy.context.object
cam.data.type='ORTHO'
cam.data.ortho_scale=1.25
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath='//front.png'
scene['study_dimensions_mm']=json.dumps(plan,sort_keys=True)
bpy.ops.wm.save_as_mainfile(filepath=str(Path.cwd()/'editable.blend'),compress=True)
bpy.ops.render.render(write_still=True)
if plan['hero']:
    scene.render.film_transparent=False
    bpy.ops.mesh.primitive_plane_add(size=20,location=(0,0,-.0001))
    deck=material('Concrete',(.245,.265,.28),.88)
    nodes=deck.node_tree.nodes
    noise=nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=3300
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.27
    bump.inputs['Distance'].default_value=.003
    deck.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
    deck.node_tree.links.new(bump.outputs['Normal'],nodes.get('Principled BSDF').inputs['Normal'])
    bpy.context.object.data.materials.append(deck)
    target=Vector((0,0,h*.47))
    cam.location=(1.35,-2.3,h*.47+1.1)
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=max(h*1.35,.91)
    scene.render.filepath='//angle.png'
    bpy.ops.render.render(write_still=True)
