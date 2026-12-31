"""Synthetic Unreal 5.6 Python API fixtures. No game assets or live editor."""
import sys
import unittest
from unittest.mock import Mock, patch

import test_v61


class SceneChecks(unittest.TestCase):
    def setUp(self):
        self.fixture = test_v61.Character()
        self.fixture.setUp()
        self.api = self.fixture.api
        self.m = self.fixture.m
        self.level = self.fixture.level
        self.api.MaterialInterface = type('Material', (), {})
        self.api.EditorUtilityLibrary.get_selected_assets.return_value = []
        self.actors = Mock()
        self.actors.get_all_level_actors.return_value = []
        self.actors.get_selected_level_actors.return_value = []
        self.actors.destroy_actor.return_value = True
        self.progress = self.api.ScopedSlowTask.return_value.__enter__.return_value
        self.tx = self.api.ScopedEditorTransaction.return_value.__enter__.return_value

    def actor(self, name='OG61_Existing'):
        a = Mock()
        self.fixture.level_actor(a)
        a.get_actor_label.return_value = name
        a.get_path_name.return_value = '/Game/OrigenLab/Level.Level:PersistentLevel.' + name
        props = {'tags': ['ExistingTag', 'Origen61'], 'root_component': Mock()}
        a.get_editor_property.side_effect = props.__getitem__
        a.set_editor_property.side_effect = props.__setitem__
        a.get_actor_bounds.return_value = (None, self.api.Vector(50, 75, 100))
        a.set_actor_location.side_effect = lambda v, *_: setattr(a.get_actor_location, 'return_value', v)
        a.set_actor_scale3d.side_effect = lambda v: setattr(a.get_actor_scale3d, 'return_value', v)
        a.get_actor_transform.return_value.equals.return_value = True
        self.actors.get_all_level_actors.return_value.append(a)
        return a

    def spawn(self):
        a = self.actor()
        self.actors.get_all_level_actors.return_value.remove(a)
        self.actors.spawn_actor_from_object.return_value = a
        self.actors.spawn_actor_from_class.return_value = a
        return a

    def scene(self, *steps, check=lambda: None):
        return self.m.scene(dict(steps=list(steps)), self.actors, check)

    def test_unrelated_level_same_directory_rejected(self):
        a = self.actor()
        a.get_level.return_value = Mock()
        with self.assertRaises(ValueError):
            self.scene(dict(op='transform', id='Existing', position_mm=[1, 0, 0]))
        a.modify.assert_not_called()

    def test_active_level_must_be_scratch_and_editor_idle(self):
        ed = self.api.get_editor_subsystem.return_value
        ed.is_in_play_in_editor.return_value = True
        with self.assertRaises(ValueError):
            self.scene(dict(op='box', id='New'))
        ed.is_in_play_in_editor.return_value = False
        self.level.get_path_name.return_value = '/Game/Other.Level'
        with self.assertRaises(ValueError):
            self.scene(dict(op='box', id='New'))
        self.actors.spawn_actor_from_object.assert_not_called()

    def test_ambiguous_and_unowned_labels(self):
        a, b = self.actor(), self.actor()
        with self.assertRaises(ValueError):
            self.scene(dict(op='inspect', id='Existing'))
        b.get_actor_label.return_value = 'NotStudio'
        a.set_editor_property('tags', ['NotOwner'])
        with self.assertRaises(ValueError):
            self.scene(dict(op='transform', id='Existing', rotation_deg=[0, 0, 5]))
        a.modify.assert_not_called()

    def test_attached_child_and_custom_class_rejected(self):
        a = self.actor()
        a.get_attached_actors.return_value = [Mock()]
        with self.assertRaises(ValueError):
            self.scene(dict(op='transform', id='Existing', position_mm=[5, 0, 0]))
        a.get_attached_actors.return_value = []
        a.get_class.return_value = Mock()
        with self.assertRaises(ValueError):
            self.scene(dict(op='transform', id='Existing', position_mm=[5, 0, 0]))
        a.modify.assert_not_called()

    def test_units_and_transform_placement(self):
        a = self.actor()
        before = self.scene(dict(op='inspect', id='Existing'))
        result = self.scene(dict(op='transform', id='Existing', position_mm=[1500, -200, 3],
                                 scale_percent=[50, 100, 125], rotation_deg=[10, 20, 30]),
                            dict(op='inspect', id='Existing'))
        self.assertEqual(before['x_mm'], 0)
        self.assertEqual([result[k] for k in ('x_mm', 'y_mm', 'z_mm')], [1500, -200, 3])
        self.assertEqual([result[k] for k in ('width_mm', 'depth_mm', 'height_mm')], [1000, 1500, 2000])
        self.assertEqual(a.get_actor_scale3d().z, 1.25)
        self.api.Rotator.assert_called_with(roll=10, pitch=20, yaw=30)

    def test_unapplied_transform_fails_and_compensates(self):
        a = self.actor()
        a.set_actor_location.side_effect = None
        with self.assertRaises(ValueError):
            self.scene(dict(op='transform', id='Existing', position_mm=[1000, 0, 0]))
        a.set_actor_transform.assert_called_once()
        self.tx.cancel.assert_called_once()

    def test_material_rolls_back_exact_override_array(self):
        c = self.actor().get_component_by_class.return_value
        c.get_num_materials.return_value = 2
        original = [None, self.api.MaterialInterface()]
        slots = original.copy()
        chosen = self.api.MaterialInterface()
        self.api.EditorUtilityLibrary.get_selected_assets.return_value = [chosen]
        c.get_editor_property.side_effect = lambda _: slots
        c.set_editor_property.side_effect = lambda _, v: slots.__setitem__(slice(None), v)
        c.set_material.side_effect = slots.__setitem__
        c.get_material.side_effect = slots.__getitem__
        with self.assertRaises(ValueError):
            self.scene(dict(op='paint', id='Existing'), dict(op='inspect', id='Missing'))
        self.assertEqual(slots, original)
        c.set_material.assert_called_once_with(0, chosen)
        self.tx.cancel.assert_called_once()

    def test_light_intensity_round_trip_and_failure(self):
        a = self.spawn()
        a.get_class.return_value = self.api.PointLight.static_class()
        light = a.get_component_by_class.return_value
        light.get_editor_property.return_value = 700.
        result = self.scene(dict(op='light', id='Light', power=700))
        self.assertEqual(result['created'], 1)
        light.set_editor_property.assert_called_once_with('intensity', 700.)
        b = self.spawn()
        b.get_class.return_value = self.api.PointLight.static_class()
        b.get_component_by_class.return_value.get_editor_property.return_value = 0.
        with self.assertRaises(ValueError):
            self.scene(dict(op='light', id='LightB', power=700))
        self.actors.destroy_actor.assert_called_once_with(b)

    def test_spawn_elsewhere_reports_uncertain_without_mutation(self):
        a = self.spawn()
        a.get_level.return_value = Mock()
        out = self.scene(dict(op='box', id='New'))
        self.assertEqual(out['status'], 'uncertain')
        a.set_actor_label.assert_not_called()
        self.actors.destroy_actor.assert_not_called()
        self.tx.cancel.assert_not_called()

    def test_duplicate_copies_geometry_and_slot_overrides_only(self):
        a = self.actor()
        src = a.get_component_by_class.return_value
        mesh = self.api.StaticMesh()
        slots = [self.api.MaterialInterface(), None]
        src.get_editor_property.side_effect = {'static_mesh': mesh, 'override_materials': slots}.__getitem__
        target = self.spawn().get_component_by_class.return_value
        target.get_editor_property.return_value = slots
        self.scene(dict(op='duplicate', id='Dup', **{'from': 'Existing'}))
        self.assertIs(self.actors.spawn_actor_from_object.call_args.args[0], mesh)
        target.set_editor_property.assert_called_once_with('override_materials', slots)
        self.actors.duplicate_actor.assert_not_called()

    def test_mid_batch_user_cancellation(self):
        a = self.spawn()
        self.progress.should_cancel.side_effect = [False, True]
        out = self.scene(dict(op='sphere', id='Ball'), dict(op='inspect', id='Ball'))
        self.assertEqual(out['status'], 'declined')
        self.actors.destroy_actor.assert_called_once_with(a)
        self.tx.cancel.assert_called_once()

    def test_revocation_between_steps(self):
        a = self.spawn()
        with self.assertRaises(ValueError):
            self.scene(dict(op='box', id='Box'), dict(op='inspect', id='Box'),
                       check=Mock(side_effect=[None, ValueError('expired')]))
        self.actors.destroy_actor.assert_called_once_with(a)

    def test_incomplete_recovery_continues_other_repairs(self):
        a = self.actor()
        self.spawn()
        self.actors.destroy_actor.return_value = False
        out = self.scene(dict(op='transform', id='Existing', position_mm=[2, 0, 0]),
                         dict(op='sphere', id='Ball'), dict(op='inspect', id='Missing'))
        self.assertEqual(out, dict(status='uncertain', warnings=1))
        a.set_actor_transform.assert_called_once()

    def test_source_report_and_invalid_lod(self):
        ed = self.api.get_editor_subsystem.return_value
        ed.get_lod_count.return_value = 3
        ed.get_number_verts.side_effect = [900, 800, 800, 900, 0, 300]
        mesh = self.api.StaticMesh()
        mesh.get_editor_property = Mock(return_value=[None, None])
        self.api.EditorUtilityLibrary.get_selected_assets.return_value = [mesh]
        with patch.dict(sys.modules, {'unreal': self.api}):
            out = self.m.character(dict(action='source_report'), self.actors)
            self.assertEqual(out, dict(status='inspected', vertices=900, lods=3, materials=2, warnings=1))
            with self.assertRaises(ValueError):
                self.m.character(dict(action='source_report'), self.actors)

    def rig(self):
        actor = self.actor()
        self.actors.get_selected_level_actors.return_value = [actor]
        components = [Mock(), Mock()]
        actor.get_components_by_class.return_value = components
        for c in components:
            c.get_num_bones.return_value = 12
            c.get_num_materials.return_value = 3
            c.get_num_lods.return_value = 5
            c.get_forced_lod.return_value = 3
            c.set_forced_lod.side_effect = lambda n, c=c: setattr(c.get_forced_lod, 'return_value', n)
            c.get_skeletal_mesh_asset.return_value.get_all_morph_target_names.return_value = ['JawOpen']
            c.get_morph_target.return_value = .2
            c.set_morph_target.side_effect = lambda _, n, c=c: setattr(c.get_morph_target, 'return_value', n)
        return components

    def test_rig_membership_and_counts(self):
        self.rig()
        out = self.m.character(dict(action='rig_report'), self.actors)
        self.assertEqual((out['components'], out['bones'], out['materials']), (2, 24, 6))
        self.actors.get_selected_level_actors.return_value[0].get_level.return_value = Mock()
        with self.assertRaises(ValueError):
            self.m.character(dict(action='preview_lod', lod=1), self.actors)

    def test_lod_rolls_back_to_nonzero_then_auto(self):
        first, second = self.rig()
        second.set_forced_lod.side_effect = None
        with self.assertRaises(ValueError):
            self.m.character(dict(action='preview_lod', lod=1), self.actors)
        self.assertEqual(first.get_forced_lod(), 3)
        second.set_forced_lod.side_effect = lambda n: setattr(second.get_forced_lod, 'return_value', n)
        out = self.m.character(dict(action='preview_lod', lod=0), self.actors)
        self.assertEqual(out['changed'], 2)
        self.assertEqual(first.get_forced_lod(), 0)

    def test_morph_reset_and_skipped_component(self):
        first, second = self.rig()
        second.get_skeletal_mesh_asset.return_value.get_all_morph_target_names.return_value = []
        out = self.m.character(dict(action='preview_morph', name='JawOpen', weight_percent=0), self.actors)
        self.assertEqual((out['changed'], out['warnings']), (1, 1))
        self.assertEqual(first.get_morph_target('JawOpen'), 0.)
        second.set_morph_target.assert_not_called()

    def test_conform_blocks_missing_data_and_busy_plugin(self):
        f = self.fixture
        f.frame.frame_contours_contain_active_data.return_value = False
        with self.assertRaises(ValueError):
            self.m.conform(f.identity)
        f.frame.frame_contours_contain_active_data.return_value = True
        f.pose.is_capture_data_valid.return_value = False
        with self.assertRaises(ValueError):
            self.m.conform(f.identity)
        f.pose.is_capture_data_valid.return_value = True
        f.identity.is_auto_rigging_in_progress.return_value = True
        with self.assertRaises(ValueError):
            self.m.conform(f.identity)
        f.face.conform.assert_not_called()

    def test_conform_rechecks_selection_and_output_alignment(self):
        f = self.fixture
        self.api.EditorUtilityLibrary.get_selected_assets.side_effect = [[f.identity], []]
        with self.assertRaises(ValueError):
            self.m.character(dict(action='conform_identity'), self.actors)
        f.face.conform.assert_not_called()
        f.frame.get_editor_property.side_effect = {'use_to_solve': True, 'is_head_alignment_set': False}.__getitem__
        self.assertEqual(self.m.conform(f.identity)['status'], 'uncertain')

    def test_character_preflight_is_local_and_read_only(self):
        f = self.fixture
        with patch.dict(sys.modules, {'unreal': self.api}):
            check = self.m.helper('metahuman_preflight62')
        self.api.EditorUtilityLibrary.get_selected_assets.return_value = [f.identity]
        self.assertIn('contour data 1', check.report(self.m))
        f.face.conform.assert_not_called()
        f.identity.modify.assert_not_called()
        self.api.EditorUtilityLibrary.get_selected_assets.return_value = []
        parts = self.rig()
        self.api.get_editor_subsystem.return_value.get_selected_level_actors.return_value = self.actors.get_selected_level_actors()
        rows = check.report(self.m)
        self.assertEqual(rows.count('forced LOD 3, named morphs 1'), 2)
        for part in parts:
            part.modify.assert_not_called()
            part.set_forced_lod.assert_not_called()
            part.set_morph_target.assert_not_called()

    def test_missing_plugin(self):
        del self.api.MetaHumanIdentityFace
        self.assertEqual(self.m.character(dict(action='conform_identity'), self.actors), dict(status='unsupported'))


if __name__ == '__main__':
    unittest.main()
