"""Blender-only disposable native regressions. See Core/BLENDER62.md."""
import importlib.util
import json
from pathlib import Path
import sys
import unittest

import bpy

if not bpy.app.background or bpy.data.filepath or '--factory-startup' not in sys.argv:
    raise RuntimeError('Requires a fresh background Blender process with --factory-startup.')
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("adapter", Path(__file__).with_name("blender61.py"))
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
ctx = bpy.context


def step(op, identifier, **fields):
    return dict(op=op, id=identifier, **fields)


def scene(*steps):
    return adapter.run(ctx, dict(engine='blender', steps=steps))


def adjust(action='fit_surface', weight=100, limit=10, **kwargs):
    return adapter.run(ctx, dict(engine='blender', action=action, limit_mm=limit,
                                  weight_percent=weight, **kwargs))


def select(active, *others):
    for ob in ctx.selected_objects:
        ob.select_set(False)
    for ob in (active, *others):
        ob.select_set(True)
    ctx.view_layer.objects.active = active
    ctx.view_layer.update()


def obj(name):
    return bpy.data.objects['OG61_' + name]


def plane(name, z=0, flip=False, size=1):
    m = bpy.data.meshes.new(name)
    m.from_pydata([(-size,-size,z),(size,-size,z),(size,size,z),(-size,size,z)], [],
                  [(3,2,1,0) if flip else (0,1,2,3)])
    m.update()
    o = bpy.data.objects.new(name, m)
    ctx.scene.collection.objects.link(o)
    return o


def counts():
    return tuple(len(block) for block in (bpy.data.objects, bpy.data.meshes, bpy.data.lights,
                                          bpy.data.cameras, bpy.data.materials, bpy.data.shape_keys))


class Batch(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_all_ten_ops_and_selection(self):
        source = plane('Source')
        other = plane('Second')
        select(source, other)
        result = scene(step('box','Curb'), step('box','Curb_2',position_mm=[1000,0,0]),
                       step('sphere','Ball'), step('cylinder','Post'),
                       step('light','Key',power=640,rgb='abcdef'), step('camera','Lens'),
                       step('mesh_copy','Panel'),step('duplicate','D',**{'from':'Curb'}),
                       step('box','Extra'),step('paint','D',rgb='223344'),
                       step('transform','D',position_mm=[500,20,-5],scale_percent=[150,120,300]),
                       step('inspect','D'))
        self.assertEqual((9,2,1,8,12),tuple(result[k] for k in ('created','changed','inspected','vertices','triangles')))
        self.assertEqual((1500,1200,3000,500,20,-5),tuple(result[k] for k in
                         ('width_mm','depth_mm','height_mm','x_mm','y_mm','z_mm')))
        self.assertEqual(set(ctx.selected_objects),{source,other})
        self.assertEqual(ctx.active_object,source)
        self.assertEqual(obj('Key').data.energy,640)
        self.assertEqual(len(obj('Panel').data.vertices),4)
        self.assertTrue(all(abs(d-1)<1e-5 for d in obj('Post').dimensions))
        self.assertTrue(all(abs(d-1)<1e-5 for d in obj('Ball').dimensions))
        print('BL63 scene',json.dumps(result,sort_keys=True),flush=True)

    def test_rollback_and_material_slots(self):
        scene(step('box','A',rgb='123456'),step('light','L',rgb='0088ff'))
        a, light = obj('A'),obj('L')
        a.data.materials.append(bpy.data.materials.new('Other slot'))
        before = counts(),list(a.data.materials),tuple(light.data.color)
        select(a)
        with self.assertRaises(ValueError):
            scene(step('transform','A',position_mm=[80,-4,3]),step('paint','A',rgb='aaeeff'),
                  step('paint','L',rgb='abcdef'),step('box','B',rgb='111111'),step('camera','B'))
        self.assertEqual(before,(counts(),list(a.data.materials),tuple(light.data.color)))
        self.assertEqual(tuple(a.location),(0,0,0))
        self.assertEqual(ctx.active_object,a)
        scene(step('paint','A',rgb='dedeaa'))
        self.assertEqual(a.data.materials[1],before[1][1])
        self.assertNotEqual(a.data.materials[0],before[1][0])

    def test_copy_has_private_mesh_and_resolves_object_slot(self):
        source = plane('Source')
        source.data.materials.append(bpy.data.materials.new('Base'))
        source.material_slots[0].link = 'OBJECT'
        original = bpy.data.materials.new('Override')
        source.material_slots[0].material = original
        source.modifiers.new('Base only','SOLIDIFY')
        select(source)
        result = scene(step('mesh_copy','A'))
        self.assertEqual(result['ignored_modifiers'],1)
        self.assertEqual(obj('A').data.materials[0],original)
        self.assertEqual(len(obj('A').modifiers),0)
        self.assertNotEqual(obj('A').data,source.data)
        scene(step('paint','A',rgb='00ffff'))
        self.assertEqual(source.material_slots[0].material,original)
        self.assertEqual(source.data.materials[0].name,'Base')
        self.assertEqual(len(source.modifiers),1)

    def test_shared_light_and_scene_protected(self):
        scene(step('light','A'),step('box','B'))
        l = obj('A')
        linked = l.copy()
        ctx.scene.collection.objects.link(linked)
        color = tuple(l.data.color)
        with self.assertRaises(ValueError):
            scene(step('paint','A',rgb='888888'))
        self.assertEqual(tuple(l.data.color),color)
        bpy.data.scenes.new('Other').collection.objects.link(obj('B'))
        with self.assertRaises(ValueError):
            scene(step('transform','B',position_mm=[50,0,0]))
        self.assertEqual(tuple(obj('B').location),(0,0,0))

    def test_non_unit_scale_and_unselected_source_rejected(self):
        source = plane('Source')
        select(source)
        ctx.scene.unit_settings.scale_length=.01
        with self.assertRaises(ValueError):
            scene(step('box','A'))
        ctx.scene.unit_settings.scale_length=1
        source.select_set(False)
        with self.assertRaises(ValueError):
            scene(step('mesh_copy','B'))

    def test_surface_fit_nonuniform_scale_and_normal_warning(self):
        source, target = plane('Face'),plane('Target',.008,True,size=4)
        source.scale = (2,1,4)
        source.modifiers.new('Subdivision','SUBSURF')
        select(source,target)
        r = adjust(weight=50)
        self.assertEqual(r['matched'],4)
        self.assertEqual(r['normal_mismatches'],4)
        self.assertEqual(r['ignored_modifiers'],1)
        self.assertGreaterEqual(r['warnings'],2)
        self.assertEqual(set(ctx.selected_objects),{source,target})
        self.assertEqual(ctx.active_object,source)
        self.assertIsNone(source.data.shape_keys)
        self.assertIsNone(target.data.shape_keys)
        dup = obj('Adjustment')
        key = dup.data.shape_keys.key_blocks[-1]
        self.assertAlmostEqual(key.value,.5)
        self.assertAlmostEqual(key.data[0].co.z,.002)
        self.assertEqual(len(dup.modifiers),0)
        self.assertEqual(len(source.modifiers),1)

    def test_surface_limit_and_failure_cleanup(self):
        source,target = plane('Face'),plane('Target',.005,size=2)
        source.data.vertices[0].co.z=.025
        select(source,target)
        before=counts()
        with self.assertRaises(ValueError):
            adjust(limit=1)
        self.assertEqual(counts(),before)
        r = adjust()
        self.assertEqual((r['matched'],r['limited']),(3,1))
        self.assertGreater(r['warnings'],0)

    def test_inflate_group_preserves_weights_and_normals(self):
        source=plane('Hand')
        source.scale=(2,1,.5)
        group=source.vertex_groups.new(name='Finger')
        group.add([1,3],.25,'REPLACE')
        select(source)
        r=adjust('inflate_group',weight=75,limit=8,name='Finger')
        self.assertEqual(r['matched'],2)
        copy=obj('Adjustment')
        key=copy.data.shape_keys.key_blocks[-1]
        self.assertAlmostEqual(key.data[1].co.z,.004)
        self.assertEqual(key.data[0].co.z,0.)
        self.assertAlmostEqual(key.value,.75)
        self.assertAlmostEqual(copy.vertex_groups['Finger'].weight(1),.25)
        self.assertIsNone(source.data.shape_keys)
        self.assertEqual(source.data.vertices[1].co.z,0.)
        select(copy)
        with self.assertRaises(ValueError):
            adjust('inflate_group',name='Finger')

    def test_displacement_crossing_warning(self):
        m = bpy.data.meshes.new('Layers')
        m.from_pydata([(-.1,-.1,0),(.1,-.1,0),(0,.1,0),(-1,-1,.004),(1,-1,.004),(0,1,.004)],
                      [],[(0,1,2),(3,4,5)])
        m.update()
        o=bpy.data.objects.new('Layers',m)
        ctx.scene.collection.objects.link(o)
        o.vertex_groups.new(name='Front').add([0,1,2],1,'REPLACE')
        select(o)
        r=adjust('inflate_group',name='Front')
        self.assertEqual((r['crossing_samples'],r['tested_paths']),(3,3))
        self.assertGreater(r['warnings'],0)

    def test_collapse_warning(self):
        source,target=plane('Small',size=.002),plane('Edge',size=.01)
        target.location.x=.014
        select(source,target)
        r=adjust()
        self.assertGreater(r['folded_faces'],0)
        self.assertGreater(r['warnings'],0)

    def test_synthetic_head_fitting(self):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, radius=1)
        head = ctx.active_object
        head.scale = (.076,.091,.116)
        target = bpy.data.objects.new('Neutral',head.data.copy())
        ctx.scene.collection.objects.link(target)
        target.scale = (.078,.092,.119)
        select(head,target)
        r = adjust(weight=50,limit=5)
        self.assertEqual(r['matched'],len(head.data.vertices))
        self.assertEqual(r['warnings'],0)
        self.assertIsNone(head.data.shape_keys)
        self.assertIsNone(target.data.shape_keys)
        key = obj('Adjustment').data.shape_keys.key_blocks[-1]
        self.assertEqual(key.value,.5)

    def test_synthetic_finger_adjustment(self):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=1)
        finger = ctx.active_object
        finger.scale = (.01,.009,.047)
        group = finger.vertex_groups.new(name='Tip')
        ids = [v.index for v in finger.data.vertices if v.co.z > .3]
        group.add(ids,.5,'REPLACE')
        select(finger)
        r = adjust('inflate_group',name='Tip',limit=2)
        self.assertEqual(r['matched'],len(ids))
        self.assertEqual(r['warnings'],0)
        dup = obj('Adjustment')
        self.assertEqual(dup.vertex_groups.keys(),['Tip'])
        key = dup.data.shape_keys.key_blocks[-1]
        i = ids[0]
        delta = (dup.matrix_world @ key.data[i].co) - (finger.matrix_world @ finger.data.vertices[i].co)
        self.assertAlmostEqual(delta.length,.001)
        self.assertIsNone(finger.data.shape_keys)

    def test_withdrawal_during_batch(self):
        def revoke():
            raise PermissionError('Fixture withdrawal')
        scene(step('box','A'))
        before = counts()
        with self.assertRaises(PermissionError):
            adapter.run(ctx,dict(steps=[step('paint','A',rgb='99ff00'),
                step('transform','A',position_mm=[800,0,0]),step('camera','New')]),verify=revoke)
        self.assertEqual(tuple(obj('A').location),(0,0,0))
        self.assertEqual(counts(),before)
        self.assertEqual(len(obj('A').data.materials),0)
        source,target = plane('Face'),plane('Target',.004)
        select(source,target)
        before = counts()
        with self.assertRaises(PermissionError):
            adapter.run(ctx,dict(action='fit_surface',weight_percent=100,limit_mm=10),verify=revoke)
        self.assertEqual(counts(),before)
        self.assertEqual(set(ctx.selected_objects),{source,target})
        self.assertIsNone(source.data.shape_keys)

    def test_keyed_mesh_copy_budget(self):
        source = plane('Face')
        source.shape_key_add(name='Basis')
        source.shape_key_add(name='Jaw')
        select(source)
        scene(step('mesh_copy','Face'))
        copy = obj('Face')
        self.assertNotEqual(copy.data.shape_keys,source.data.shape_keys)
        copy.data.shape_keys.key_blocks[1].data[0].co.z = .002
        self.assertEqual(source.data.shape_keys.key_blocks[1].data[0].co.z,0)
        before = counts()
        old_limit = adapter.MAX_KEY_COORDS
        try:
            adapter.MAX_KEY_COORDS = 8
            with self.assertRaises(ValueError):
                scene(step('mesh_copy','Aa'),step('mesh_copy','Bb'))
        finally:
            adapter.MAX_KEY_COORDS = old_limit
        self.assertEqual(counts(),before)

    def test_copy_vertex_bound(self):
        m=bpy.data.meshes.new('CopyLimit')
        m.vertices.add(500_000)
        o=bpy.data.objects.new('Source',m)
        ctx.scene.collection.objects.link(o)
        select(o)
        before=counts()
        with self.assertRaises(ValueError):
            scene(*(step('mesh_copy',s) for s in ('A','B','C')))
        self.assertEqual(before,counts())
        result=scene(step('mesh_copy','A'),step('mesh_copy','B'),step('inspect','B'))
        self.assertEqual(result['vertices'],500_000)
        self.assertEqual(result['created'],2)
        m.vertices.add(1)
        with self.assertRaises(ValueError):
            adjust('inflate_group',name='Test')

    def test_expression_keys_world_mm_and_source(self):
        bpy.ops.mesh.primitive_cube_add()
        src=ctx.active_object
        src.scale.z=2
        ctx.view_layer.update()
        for i,n in enumerate(['Jaw','Lid.L','Lid.R']):
            src.vertex_groups.new(name=n).add([i],1,'REPLACE')
        data=adapter.run(ctx,dict(action='expression_copy'))
        copy=bpy.data.objects['OG64_Expressions']
        self.assertEqual(data['controls'],3)
        self.assertIsNone(src.data.shape_keys)
        keys=copy.data.shape_keys.key_blocks
        for i,name in enumerate(['JawOpen','Blink.L','Blink.R']):
            self.assertEqual(keys[name].value,0)
            diff=copy.matrix_world.to_3x3() @ (keys[name].data[i].co-src.data.vertices[i].co)
            self.assertAlmostEqual(diff.z, -.012 if i==0 else -.006,places=6)
            self.assertEqual(keys[name].data[6].co,src.data.vertices[6].co)

    def test_expression_cleanup_when_mask_is_empty(self):
        bpy.ops.mesh.primitive_cube_add()
        src=ctx.active_object
        for n in ['Jaw','Lid.L','Lid.R']:src.vertex_groups.new(name=n)
        with self.assertRaises(ValueError):adapter.run(ctx,dict(action='expression_copy'))
        self.assertIsNone(bpy.data.objects.get('OG64_Expressions'))
        self.assertIsNone(src.data.shape_keys)

    def test_head_rig_deforms_only_its_duplicate(self):
        bpy.ops.mesh.primitive_cube_add(size=0.2)
        original=ctx.active_object
        for n,indices in [('Jaw',[0,4]),('Eye.L',[1]),('Eye.R',[5])]:
            original.vertex_groups.new(name=n).add(indices,1,'REPLACE')
        before=[v.co.copy() for v in original.data.vertices]
        result=adapter.run(ctx,dict(action='rig_copy'))
        self.assertEqual((result['bones'],result['created']),(4,2))
        self.assertEqual(ctx.active_object,original)
        duplicate=bpy.data.objects['OG63_Head']
        rig=bpy.data.objects['OG63_Controls']
        self.assertEqual(duplicate.modifiers[0].object,rig)
        self.assertEqual(original.vertex_groups.keys(),['Jaw','Eye.L','Eye.R'])
        rig.pose.bones['Jaw'].location.x=0.01
        ctx.view_layer.update()
        ev=duplicate.evaluated_get(ctx.evaluated_depsgraph_get())
        self.assertAlmostEqual((ev.data.vertices[0].co-before[0]).length,0.01,places=5)
        self.assertAlmostEqual((ev.data.vertices[7].co-before[7]).length,0,places=5)
        self.assertEqual(before,[v.co for v in original.data.vertices])

    def test_head_rig_cleanup_and_invalid_selection(self):
        source=plane('source')
        select(source)
        with self.assertRaises(ValueError):adapter.run(ctx,dict(action='rig_copy'))
        for i,n in enumerate(('Jaw','Eye.L','Eye.R')):
            source.vertex_groups.new(name=n).add([i],1,'REPLACE')
        before=(len(bpy.data.armatures),len(bpy.data.meshes),len(bpy.data.objects))
        with self.assertRaises(RuntimeError):
            adapter.run(ctx,dict(action='rig_copy'),verify=lambda:(_ for _ in ()).throw(RuntimeError()))
        self.assertEqual(before,(len(bpy.data.armatures),len(bpy.data.meshes),len(bpy.data.objects)))
        self.assertEqual(ctx.active_object,source)
        self.assertEqual(ctx.mode,'OBJECT')

    def test_dense_grid(self):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=299,y_subdivisions=299,size=1)
        source=ctx.active_object
        target=plane('Fit',z=.003)
        select(source,target)
        r=adjust()
        self.assertEqual(r['vertices'],90_000)
        self.assertEqual(r['matched'],90_000)
        self.assertEqual(r['warnings'],0)
        self.assertLessEqual(r['tested_paths'],4096)
        self.assertIsNone(source.data.shape_keys)
        print('BL63 dense grid',json.dumps(r,sort_keys=True),flush=True)


suite=unittest.defaultTestLoader.loadTestsFromTestCase(Batch)
report=unittest.TextTestRunner(verbosity=2).run(suite)
if not report.wasSuccessful():
    raise RuntimeError('Blender native batch tests failed')
if sys.platform.startswith('linux'):
    import resource
    print('BL63 process peak RSS KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
