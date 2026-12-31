"""Three fixed MCP test actions on a disposable background scene. No arbitrary code or input paths."""
import bpy, sys, json, math, base64, hashlib
from pathlib import Path
from mathutils import Vector
if not bpy.app.background or sys.argv[-1]!='--origen-v55-test':raise RuntimeError('Test fixture only')
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.cycles.samples=5
s.cycles.use_denoising=False
s.cycles.seed=32
s.cycles.device='CPU'
s.render.resolution_percentage=100
s.render.resolution_x=s.render.resolution_y=256
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGB'
s.world=bpy.data.worlds.new('Test world')
s.world.use_nodes=True
s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.18,.23,.27,1)
bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.18,depth=1,location=(0,0,.5))
post=bpy.context.object
post.name='Test signal post'
mat=bpy.data.materials.new('Test paint')
mat.use_nodes=True
paint=mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color']
paint.default_value=(.75,.23,.025,1)
post.data.materials.append(mat)
for f in post.data.polygons:f.use_smooth=abs(f.normal.z)<.01
mod=post.modifiers.new('Trim','BEVEL')
mod.width=.016
mod.segments=4
target=Vector((0,0,.5))
bpy.ops.object.camera_add(location=(1.5,-3,1.5))
cam=s.camera=bpy.context.object
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO'
cam.data.ortho_scale=1.54
bpy.ops.object.light_add(type='AREA',location=(-1,-1.5,2.4))
light=bpy.context.object
light.data.energy=95
light.data.size=1.2
light.rotation_euler=(target-light.location).to_track_quat('-Z','Y').to_euler()
original=(post.location.copy(),tuple(paint.default_value))
phase=0
actions=['capture','change','restore']
tools=[dict(name=k,description='Disposable scene only. '+k,inputSchema=dict(type='object',properties={},additionalProperties=False),
    annotations=dict(readOnlyHint=k=='capture',destructiveHint=k!='capture')) for k in actions]
def action(params):
    global phase
    if phase>=3 or params.get('name')!=actions[phase] or params.get('arguments')!={}:raise ValueError()
    if phase==1:
        post.location.x=.38
        paint.default_value=(.01,.35,.52,1)
    if phase==2:
        post.location=original[0]
        paint.default_value=original[1]
    label=actions[phase]
    phase+=1
    p=Path.cwd()/(label+'.png')
    if p.exists() or p.is_symlink(): raise ValueError()
    s.render.filepath=str(p)
    bpy.ops.render.render(write_still=True)
    data=p.read_bytes()
    result=dict(position_mm=[round(1000*v) for v in post.location],color=[round(v,4) for v in paint.default_value],
                pixel_sha256=hashlib.sha256(bytes(round(255*v) for v in bpy.data.images.load(str(p),check_existing=False).pixels[:])).hexdigest(),
                blender=bpy.app.version_string)
    return dict(content=[dict(type='image',mimeType='image/png',data=base64.b64encode(data).decode()),dict(type='text',text=json.dumps(result))],structuredContent=result)
def handle(m):
    if 'id' not in m:return
    r=dict(id=m['id'],jsonrpc='2.0')
    try:
        if m['method']=='initialize':r['result']=dict(protocolVersion=m['params']['protocolVersion'],capabilities=dict(tools={}),serverInfo=dict(name='blender-background-fixture',version='55'))
        elif m['method']=='tools/list':r['result']=dict(tools=tools)
        elif m['method']=='tools/call':r['result']=action(m['params'])
        else:raise ValueError()
    except Exception:r['error']=dict(code=-32602,message='Fixed test failed')
    print('\nORIGEN_TEST '+json.dumps(r,separators=(',',':')),flush=True)
for line in sys.stdin:
    if len(line)>65536:break
    handle(json.loads(line))
