"""Run this trusted file with link61.py next to it. F3 > Origen Apply Reviewed Job."""
bl_info={'name':'Origen Studio 64','author':'Origen Technologies','version':(1,1,0),'blender':(4,0,0),'category':'Object'}
import bpy
import importlib.util
import math
import sys
import time
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def source_file():
    # Blender's Text Editor can set __file__ to the Text datablock name,
    # independent of the absolute path of the loaded external script.
    space = bpy.context.space_data
    if __name__ == '__main__' and space and space.type == 'TEXT_EDITOR':
        text = space.text
        if not text or text.library or not text.filepath:
            raise RuntimeError('Open the extracted blender61.py as an external file.')
        path = Path(bpy.path.abspath(text.filepath)).resolve(strict=True)
        if (path.name != 'blender61.py' or
                path.read_text(encoding='utf-8-sig').rstrip('\n') != text.as_string().rstrip('\n')):
            raise RuntimeError('Reload the trusted blender61.py from the extracted build.')
        return path
    return Path(__file__).resolve(strict=True)


SOURCE = source_file()


def connect():
    f=SOURCE.with_name('link61.py')
    spec=importlib.util.spec_from_file_location('origen_link61',f)
    link=importlib.util.module_from_spec(spec)
    prior=sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode=True
        spec.loader.exec_module(link)
    finally:sys.dont_write_bytecode=prior
    return link.Link()

def check(value):
    if not value: raise ValueError('Check the active scene, object type, selection and plan')

# Bounds apply to real geometry at the base mesh. Modifier evaluation may expand
# without bound and is intentionally not used for copy, adjustment or inspection.
MAX_SHAPE_VERTICES = 500_000
MAX_COPY_VERTICES = 1_000_000
MAX_CORNERS = 3_000_000
MAX_KEY_COORDS = 3_000_000
MAX_RAYS = 4_096


def bounded(mesh, limit):
    check(0 < len(mesh.vertices) <= limit and len(mesh.loops) <= MAX_CORNERS
          and len(mesh.edges) <= MAX_CORNERS)


def surface(mesh, world):
    check(len(mesh.polygons) > 0)
    return BVHTree.FromPolygons([world @ v.co for v in mesh.vertices],
                                [p.vertices[:] for p in mesh.polygons])


def quality(mesh, world, key, checkpoint):
    """Compare actual weighted geometry. Test a bounded sample of displacement
    paths against other faces of the source. This is not a collision proof."""
    if not mesh.polygons or key.value == 0:
        return dict(folded_faces=0, crossing_samples=0, tested_paths=0)
    tree = surface(mesh, world)
    crossings = tested = folds = 0
    stride = math.ceil(len(mesh.vertices) / MAX_RAYS)
    weight = key.value
    for i in range(0, len(mesh.vertices), stride):
        start = world @ mesh.vertices[i].co
        delta = ((world @ key.data[i].co) - start) * weight
        if delta.length <= 2e-6:
            continue
        tested += 1
        direction = delta.normalized()
        _, _, index, _ = tree.ray_cast(start + direction * 1e-6, direction, delta.length - 1e-6)
        if index is not None and i not in mesh.polygons[index].vertices:
            crossings += 1
    # Check each original triangle at the preview weight for collapse or reversal.
    mesh.calc_loop_triangles()
    for i, tri in enumerate(mesh.loop_triangles):
        if i % 16384 == 0:
            checkpoint()
        a, b, c = [mesh.vertices[i].co for i in tri.vertices]
        a1, b1, c1 = [mesh.vertices[i].co.lerp(key.data[i].co, weight) for i in tri.vertices]
        if (b-a).cross(c-a).dot((b1-a1).cross(c1-a1)) <= 0:
            folds += 1
    return dict(folded_faces=folds, crossing_samples=crossings, tested_paths=tested)


def new_object(context, created, name, data):
    item = bpy.data.objects.new(name, data)
    created.append(item)
    context.scene.collection.objects.link(item)
    item['og61'] = True
    return item


def base_copy(context, created, name, source):
    # New object, independent mesh, no scripts, drivers, parent or live modifiers.
    item = new_object(context, created, name, source.data.copy())
    item.data.animation_data_clear()
    if item.data.shape_keys:
        check(item.data.shape_keys != source.data.shape_keys)
        item.data.shape_keys.animation_data_clear()
    # In Blender 4.3 Mesh.copy already carries vertex group names and weights.
    if not item.vertex_groups:
        for group in source.vertex_groups:
            item.vertex_groups.new(name=group.name)
    check(item.vertex_groups.keys() == source.vertex_groups.keys())
    for i, slot in enumerate(source.material_slots):
        if slot.link == 'OBJECT':
            item.data.materials[i] = slot.material
    return item


def shape(context, plan, created, checkpoint):
    active = context.active_object
    check(active and active.type == 'MESH' and active.select_get() and active.data.shape_keys is None)
    bounded(active.data, MAX_SHAPE_VERTICES)
    world = active.matrix_world.copy()
    inv = world.inverted()
    normal = inv.to_3x3().transposed()
    distance = plan['limit_mm'] * .001
    check(.001 <= distance <= .05 and 0 <= plan['weight_percent'] <= 100)
    ignored = len(active.modifiers)
    if plan['action'] == 'fit_surface':
        targets = [o for o in context.selected_objects if o != active and o.type == 'MESH']
        check(len(targets) == 1)
        target = targets[0]
        bounded(target.data, MAX_SHAPE_VERTICES)
        check(target.matrix_world.to_3x3().determinant() != 0)
        tree = surface(target.data, target.matrix_world)
        ignored += len(target.modifiers)
    else:
        group = active.vertex_groups.get(plan['name'])
        check(group is not None)

    dup = base_copy(context, created, 'OG61_Adjustment', active)
    dup.matrix_world = world
    context.view_layer.update()
    # Parenting with shear cannot always be represented by a detached object.
    check(all(abs(x-y) < 1e-5 for a,b in zip(dup.matrix_world, world) for x,y in zip(a,b)))
    dup.shape_key_add(name='Basis', from_mix=False)
    key = dup.shape_key_add(name='Origen ' + plan['action'], from_mix=False)
    key.value = plan['weight_percent'] / 100.0
    matched = limited = mismatches = 0
    for i, v in enumerate(active.data.vertices):
        if i % 16384 == 0:
            checkpoint()
        start = world @ v.co
        direction = (normal @ v.normal).normalized()
        if plan['action'] == 'fit_surface':
            point, face_normal, _, _ = tree.find_nearest(start, distance)
            if point is None:
                limited += 1
                continue
            if direction.dot(face_normal) < .5:
                mismatches += 1
        else:
            w = next((g.weight for g in v.groups if g.group == group.index), 0)
            if w <= 0 or direction.length == 0:
                continue
            point = start + direction * distance * w
        key.data[i].co = inv @ point
        matched += 1
    check(matched)
    if plan['action'] == 'fit_surface':
        del tree
    metrics = quality(active.data, world, key, checkpoint)
    flags = (limited, mismatches, ignored, metrics['folded_faces'], metrics['crossing_samples'])
    return dict(status='applied', created=1, matched=matched, limited=limited,
                vertices=len(key.data), warnings=sum(bool(n) for n in flags),
                normal_mismatches=mismatches, ignored_modifiers=ignored, **metrics)


def expression_copy(context, created, checkpoint):
    """Editable local-Z controls on an independent mesh. Painted masks define the moving surface."""
    src=context.active_object
    check(src and src.type=='MESH' and src.select_get() and len(context.selected_objects)==1)
    check(not src.library and not src.data.library and not src.data.shape_keys and src.data.polygons)
    bounded(src.data, MAX_SHAPE_VERTICES)
    world=src.matrix_world
    scale=(world.to_3x3() @ Vector((0,0,1))).length
    check(scale>1e-6 and world.to_3x3().determinant()>1e-10)
    controls=[('Jaw','JawOpen',-.012),('Lid.L','Blink.L',-.006),('Lid.R','Blink.R',-.006)]
    check(all(src.vertex_groups.get(group) for group,_,_ in controls))
    mesh=base_copy(context,created,'OG64_Expressions',src)
    mesh.matrix_world=world.copy()
    mesh.shape_key_add(name='Basis',from_mix=False)
    matched=0
    for group,name,distance in controls:
        index=src.vertex_groups[group].index
        key=mesh.shape_key_add(name=name,from_mix=False)
        key.value=0
        count=0
        for i,v in enumerate(src.data.vertices):
            if i%8192==0:checkpoint()
            weight=next((g.weight for g in v.groups if g.group==index),0)
            check(0<=weight<=1)
            if weight:
                key.data[i].co.z+=distance*weight/scale
                count+=1
        check(count>0)
        matched+=count
    context.view_layer.update()
    return dict(status='applied',created=1,vertices=len(src.data.vertices),matched=matched,
                controls=3,warnings=int(bool(src.modifiers)),ignored_modifiers=len(src.modifiers))


def rig_copy(context, created, checkpoint):
    """Copy a head with painted jaw and eye masks into a four-bone editable preview."""
    source=context.active_object
    check(source and source.type=='MESH' and source.select_get() and source.data.shape_keys is None)
    check(len(context.selected_objects)==1 and not source.library and not source.data.library)
    bounded(source.data, MAX_SHAPE_VERTICES)
    check(len(source.data.polygons)>0 and source.matrix_world.to_3x3().determinant()>0)
    groups=['Jaw','Eye.L','Eye.R']
    check(all(source.vertex_groups.get(n) for n in groups))
    lookup={source.vertex_groups[n].index:n for n in groups}
    centers={n:Vector((0,0,0)) for n in ['Head']+groups}
    mass={n:0.0 for n in centers}
    weights={}
    for i,v in enumerate(source.data.vertices):
        if i%8192==0:checkpoint()
        vals={lookup[g.group]:g.weight for g in v.groups if g.group in lookup and g.weight>0}
        total=sum(vals.values())
        check(total<=1.00001)
        vals['Head']=max(0,1-total)
        for n,w in vals.items():
            if not w:continue
            centers[n]+=w*v.co
            mass[n]+=w
            weights.setdefault((n,round(w,5)),[]).append(i)
    check(all(v>0.001 for v in mass.values()))
    for n in centers:centers[n]/=mass[n]
    check((centers['Eye.L']-centers['Eye.R']).length>0.00001)
    mesh=base_copy(context,created,'OG63_Head',source)
    mesh.matrix_world=source.matrix_world.copy()
    mesh.vertex_groups.clear()
    for n in centers:mesh.vertex_groups.new(name=n)
    for (n,w),indices in weights.items():mesh.vertex_groups[n].add(indices,w,'REPLACE')
    rig=new_object(context,created,'OG63_Controls',bpy.data.armatures.new('OG63_Armature'))
    rig.matrix_world=mesh.matrix_world.copy()
    context.view_layer.update()
    check(all(abs(a-b)<1e-5 for row1,row2 in zip(mesh.matrix_world,source.matrix_world) for a,b in zip(row1,row2)))
    length=(centers['Eye.L']-centers['Eye.R']).length*0.4
    for o in list(context.selected_objects):o.select_set(False)
    rig.select_set(True)
    context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for n,point in centers.items():
            bone=rig.data.edit_bones.new(n)
            bone.head=point
            bone.tail=point+Vector((0,0,length))
            if n!='Head':bone.parent=rig.data.edit_bones['Head']
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    modifier=mesh.modifiers.new(name='Origen controls',type='ARMATURE')
    modifier.object=rig
    rig.show_in_front=True
    context.view_layer.update()
    return dict(status='applied',created=2,bones=4,vertices=len(source.data.vertices),
                ignored_modifiers=len(source.modifiers),warnings=int(bool(source.modifiers)))


def primitive(context, created, name, op):
    import bmesh
    check(op in ('box', 'sphere', 'cylinder'))
    item = new_object(context, created, name, bpy.data.meshes.new(name))
    bm = bmesh.new()
    try:
        bm.loops.layers.uv.new()
        if op == 'box':
            bmesh.ops.create_cube(bm, size=1, calc_uvs=True)
        elif op == 'sphere':
            bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=.5, calc_uvs=True)
        else:
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32,
                                  radius1=.5, radius2=.5, depth=1, calc_uvs=True)
        bm.to_mesh(item.data)
    finally:
        bm.free()
    return item


def run(context, plan, verify=None):
    check(context.mode == 'OBJECT' and context.scene.unit_settings.scale_length == 1.0)
    context.view_layer.update()
    created, prior, materials = [], {}, []
    active = context.active_object
    selected = list(context.selected_objects)

    last_check = time.monotonic()

    def checkpoint(force=False):
        nonlocal last_check
        if verify and (force or time.monotonic() - last_check >= 2.0):
            verify()
            last_check = time.monotonic()

    def lookup(identifier):
        item = context.scene.objects.get('OG61_' + identifier)
        check(item is not None and item.get('og61') and not item.library and
              not item.override_library and not item.parent and len(item.users_scene) == 1)
        return item

    def remember(item):
        if item not in created and item not in prior:
            prior[item] = (item.matrix_world.copy(),
                           list(item.data.materials) if item.type == 'MESH' else None,
                           tuple(item.data.color) if item.type == 'LIGHT' else None)

    def paint(item, rgb):
        check(item.type in ('LIGHT', 'MESH') and item.data.users == 1 and
              not item.data.library and not item.data.override_library)
        color = tuple((int(rgb[i:i+2], 16)/255.0)**2.2 for i in (0, 2, 4))
        if item.type == 'LIGHT':
            item.data.color = color
            return
        check(not item.material_slots or item.material_slots[0].link == 'DATA')
        m = bpy.data.materials.new('OG61_' + rgb)
        materials.append(m)
        m.diffuse_color = (*color, 1)
        m.use_nodes = True
        bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bs.inputs['Base Color'].default_value = (*color, 1)
        if item.data.materials:
            item.data.materials[0] = m
        else:
            item.data.materials.append(m)

    stats = dict(created=0, changed=0, inspected=0, vertices=0, triangles=0,
                 ignored_modifiers=0, warnings=0)
    total = corners = edges = key_coords = 0
    try:
        if plan.get('action')=='expression_copy':
            result=expression_copy(context,created,checkpoint)
            checkpoint(force=True)
            return result
        if plan.get('action')=='rig_copy':
            result=rig_copy(context,created,checkpoint)
            checkpoint(force=True)
            return result
        if 'action' in plan:
            check(plan['action'] in ('fit_surface', 'inflate_group'))
            result = shape(context, plan, created, checkpoint)
            checkpoint(force=True)
            return result
        for step in plan['steps']:
            checkpoint()
            op = step['op']
            name = 'OG61_' + step['id']
            if op in ('inspect', 'transform', 'paint'):
                o = lookup(step['id'])
                if op == 'inspect':
                    stats['inspected'] += 1
                    context.view_layer.update()
                    if o.type == 'MESH':
                        stats['vertices'] += len(o.data.vertices)
                        stats['triangles'] += len(o.data.loops) - 2*len(o.data.polygons)
                        stats['ignored_modifiers'] += len(o.modifiers)
                    stats.update(zip(('width_mm','depth_mm','height_mm'), [round(d*1000) for d in o.dimensions]))
                    stats.update(zip(('x_mm','y_mm','z_mm'), [round(d*1000) for d in o.matrix_world.translation]))
                    continue
                check(not o.constraints and not o.animation_data)
                remember(o)
                stats['changed'] += 1
            else:
                check(bpy.data.objects.get(name) is None)
                if op in ('mesh_copy', 'duplicate'):
                    src = active if op == 'mesh_copy' else lookup(step['from'])
                    check(src and src.type == 'MESH' and (op != 'mesh_copy' or src in selected))
                    bounded(src.data, MAX_COPY_VERTICES)
                    if src.data.shape_keys:
                        key_coords += len(src.data.shape_keys.key_blocks) * len(src.data.vertices)
                        check(key_coords <= MAX_KEY_COORDS)
                    total += len(src.data.vertices)
                    corners += len(src.data.loops)
                    edges += len(src.data.edges)
                    check(total <= MAX_COPY_VERTICES and max(corners, edges) <= MAX_CORNERS)
                    stats['ignored_modifiers'] += len(src.modifiers)
                    o = base_copy(context, created, name, src)
                elif op in ('camera', 'light'):
                    data = bpy.data.cameras.new(name) if op == 'camera' else bpy.data.lights.new(name, 'POINT')
                    o = new_object(context, created, name, data)
                    if op == 'light':
                        o.data.energy = step.get('power', 1000)
                else:
                    o = primitive(context, created, name, op)
                stats['created'] += 1
                check(o.name == name and context.scene.objects.get(name) == o)
            if 'position_mm' in step:
                o.location = Vector(step['position_mm']) * .001
            if 'rotation_deg' in step:
                check(o.rotation_mode == 'XYZ')
                o.rotation_euler = [math.radians(v) for v in step['rotation_deg']]
            if 'scale_percent' in step:
                o.scale = Vector(step['scale_percent']) * .01
            if step.get('rgb'):
                paint(o, step['rgb'])
        context.view_layer.update()
        checkpoint(force=True)
        stats['warnings'] = int(stats['ignored_modifiers'] > 0)
        return dict(status='applied' if stats['created'] + stats['changed'] else 'inspected', **stats)
    except Exception:
        for o, (matrix, mats, color) in prior.items():
            o.matrix_world = matrix
            # Do not touch shared data when the attempted paint was refused.
            if mats is not None and list(o.data.materials) != mats:
                if mats:
                    o.data.materials[0] = mats[0]
                else:
                    o.data.materials.clear()
            if color is not None and tuple(o.data.color) != color:
                o.data.color = color
        for o in reversed(created):
            data, kind = o.data, o.type
            bpy.data.objects.remove(o, do_unlink=True)
            if data and not data.users:
                {'MESH':bpy.data.meshes, 'ARMATURE':bpy.data.armatures, 'CAMERA':bpy.data.cameras, 'LIGHT':bpy.data.lights}[kind].remove(data)
        context.view_layer.update()
        raise
    finally:
        for m in materials:
            if not m.users:
                bpy.data.materials.remove(m)
        for o in context.selected_objects:
            if o not in selected:
                o.select_set(False)
        for o in selected:
            o.select_set(True)
        context.view_layer.objects.active = active


class ORIGEN_OT_apply61(bpy.types.Operator):
    bl_idname='origen.apply61'
    bl_label='Origen Apply Reviewed Job'
    bl_options={'UNDO'}
    def invoke(self,context,event):
        return context.window_manager.invoke_confirm(self,event)
    def execute(self,context):
        try:
            link=connect();plan,_=link.claim('blender');link.check()
        except Exception:
            self.report({'ERROR'},'Open STUDIO.cmd and approve one Blender job first.');return {'CANCELLED'}
        try:result=run(context,plan,verify=link.check)
        except Exception:
            try:link.finish(status='failed')
            except Exception:pass
            self.report({'ERROR'},'Check approval, IDs, selection and unit scale. Inspect scene before retry.');return {'CANCELLED'}
        if result.get('warnings'):
            self.report({'WARNING'}, 'Check base modifiers, missed vertices and fit quality in Studio before using this copy.')
        try:link.finish(**result)
        except Exception:self.report({'WARNING'},'Scene updated, result not confirmed. Do not repeat the job.')
        return {'FINISHED'}

def draw_apply(self, context):
    self.layout.operator_context = 'INVOKE_DEFAULT'
    self.layout.operator(ORIGEN_OT_apply61.bl_idname)


def register():
    bpy.utils.register_class(ORIGEN_OT_apply61)
    # F3 in a default install only indexes operators that a menu exposes.
    bpy.types.VIEW3D_MT_object.append(draw_apply)


def unregister():
    bpy.types.VIEW3D_MT_object.remove(draw_apply)
    bpy.utils.unregister_class(ORIGEN_OT_apply61)


if __name__ == '__main__':
    register()
