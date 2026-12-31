"""Run only in a disposable Blender process. Synthetic, offline material, world and triangle."""
from pathlib import Path
import tempfile, sys, json, struct
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_import import create
from polyhaven_assets import MAPS, safe_gltf, verify, digest


def test(parent,kind):
    f=parent/kind
    f.mkdir()
    if kind=='model':
        raw=struct.pack('<9f',0,0,0,1,0,0,0,1,0)
        (f/'mesh.bin').write_bytes(raw)
        model={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],
            "nodes":[{"mesh":0,"name":"OrigenTriangle"}],"meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}],
            "buffers":[{"uri":"mesh.bin","byteLength":len(raw)}],"bufferViews":[{"buffer":0,"byteLength":len(raw)}],
            "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}]}
        (f/'model.gltf').write_bytes(safe_gltf(json.dumps(model).encode(),{'mesh.bin'}))
    else:
        for k in (MAPS if kind=='texture' else ['hdri']):
            img=bpy.data.images.new(k,8,8,float_buffer=kind=='hdri')
            img.file_format='HDR' if kind=='hdri' else 'PNG'
            img.filepath_raw=str(f/(k+('.hdr' if kind=='hdri' else '.png')))
            img.save()
    m=f/'manifest.json'
    m.write_text(json.dumps(dict(asset="fixture",kind=kind,resolution="1k",files={p.name:digest(p) for p in f.iterdir()})))
    name=create(verify(f,digest(m)),f,swatch=kind=='texture')
    if kind=='model':assert len(bpy.data.objects['OrigenTriangle'].data.polygons)==1
    elif kind=='texture':
        assert bpy.context.object.name.startswith('Origen Material Preview')
        assert bpy.context.object.active_material.name==name
        assert bpy.context.object.data.uv_layers.active
        print('PASS swatch')
        tree=bpy.data.materials[name].node_tree
        bsdf=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        assert all(bsdf.inputs[x].is_linked for x in ['Normal','Metallic','Roughness','Base Color'])
        assert next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL').inputs['Displacement'].is_linked
    else:assert bpy.context.scene.world.node_tree.nodes.get('Background').inputs['Color'].is_linked
    print('PASS',kind)


with tempfile.TemporaryDirectory() as tmp:
    for kind in ('texture','hdri','model'):test(Path(tmp),kind)
