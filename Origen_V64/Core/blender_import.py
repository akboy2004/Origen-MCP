"""Reviewed Blender import. Use a new unsaved scene, no save or arbitrary scripts."""
from pathlib import Path
import sys


def create(pack,folder,*,swatch=False):
    import bpy
    if swatch and (pack['kind']!='texture' or bpy.context.mode!='OBJECT'):
        raise ValueError('Use a texture pack in object mode')
    if bpy.data.filepath:
        raise RuntimeError("Open an unsaved test scene first")
    name="PolyHaven_"+pack['asset']+'_'+pack['resolution']
    if pack['kind']=='model':
        if bpy.ops.import_scene.gltf(filepath=str(folder/'model.gltf'))!={'FINISHED'}:
            raise RuntimeError('glTF import failed')
        return 'model'
    if pack['kind']=='hdri':
        obj=bpy.data.worlds.new(name)
        obj.use_nodes=True
        tree=obj.node_tree
        env=tree.nodes.new('ShaderNodeTexEnvironment')
        env.image=bpy.data.images.load(str(folder/next(iter(pack['files']))),check_existing=False)
        bg=next(n for n in tree.nodes if n.type=='BACKGROUND')
        env.location=(-430,0)
        tree.links.new(env.outputs['Color'],bg.inputs['Color'])
        bpy.context.scene.world=obj
        return obj.name
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    tree=mat.node_tree
    bsdf=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    tex={}
    for i,filename in enumerate(sorted(pack['files'])):
        key=filename.split('.')[0]
        image=bpy.data.images.load(str(folder/filename),check_existing=False)
        image.colorspace_settings.name='sRGB' if key=='diff' else 'Non-Color'
        node=tree.nodes.new('ShaderNodeTexImage')
        node.image=image
        node.label=key
        node.location=(-950,600-320*i)
        tex[key]=node.outputs['Color']
    color=tex['diff']
    if 'ao' in tex:
        mix=tree.nodes.new('ShaderNodeMixRGB')
        mix.location=(-520,420)
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1
        tree.links.new(color,mix.inputs[1])
        tree.links.new(tex['ao'],mix.inputs[2])
        color=mix.outputs[0]
    tree.links.new(color,bsdf.inputs['Base Color'])
    for key,socket in [('metal','Metallic'),('rough','Roughness')]:
        if key in tex: tree.links.new(tex[key],bsdf.inputs[socket])
    if 'nor_gl' in tex:
        normal=tree.nodes.new('ShaderNodeNormalMap')
        normal.location=(-400,-150)
        tree.links.new(tex['nor_gl'],normal.inputs['Color'])
        tree.links.new(normal.outputs['Normal'],bsdf.inputs['Normal'])
    if 'disp' in tex:
        disp=tree.nodes.new('ShaderNodeDisplacement')
        disp.location=(-290,-530)
        disp.inputs['Scale'].default_value=0.025
        tree.links.new(tex['disp'],disp.inputs['Height'])
        tree.links.new(disp.outputs[0],output.inputs['Displacement'])
    mat.use_fake_user=True
    if swatch:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=1,location=(3,0,1))
        obj=bpy.context.object
        obj.name='Origen Material Preview'
        obj.data.materials.append(mat)
        for face in obj.data.polygons:face.use_smooth=True
    return mat.name


def main():
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from polyhaven_assets import verify
    options=sys.argv[sys.argv.index('--')+1:]
    swatch=options[:1]==['--swatch']
    if swatch:options=options[1:]
    if options[:1]==['--request']:
        from material_review import consume
        _,rid,pin=options
        pack,folder=consume(rid,pin)
    else:
        path,pin=options
        folder=Path(path).absolute()
        pack=verify(folder,pin)
    print('Imported',create(pack,folder,swatch=swatch))


if __name__=='__main__':main()
