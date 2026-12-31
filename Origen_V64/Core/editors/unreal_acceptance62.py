"""Opt-in native UE acceptance. Execute in an empty, saved /Game/OrigenLab/OrigenAcceptance map."""
import importlib.util
from pathlib import Path
import sys
import unreal as ue


def load():
    spec = importlib.util.spec_from_file_location('origen_unreal62_tested', Path(__file__).with_name('unreal61.py'))
    module = importlib.util.module_from_spec(spec)
    prior = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = prior
    return module


def check(ok, message):
    if not ok:
        raise RuntimeError('V64 Unreal acceptance: ' + message)


def confirm(text):
    return ue.EditorDialog.show_message('Origen local test only', text, ue.AppMsgType.YES_NO) == ue.AppReturnType.YES


def run():
    m = load()
    context = m.active()
    world, level = context
    name = '/Game/OrigenLab/OrigenAcceptance.OrigenAcceptance'
    check(world.get_path_name() == name and level.get_path_name() == name + ':PersistentLevel',
          'use only the designated test map and its persistent level')
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    assets = list(ue.EditorUtilityLibrary.get_selected_assets())

    def guard():
        check(m.active() == context, 'test level changed')
        check(list(ue.EditorUtilityLibrary.get_selected_assets()) == assets, 'selection changed')

    def batch(*steps):
        guard()
        return m.scene({'engine': 'unreal', 'steps': list(steps)}, actors, guard)

    def find():
        result = {}
        for a in actors.get_all_level_actors():
            label = a.get_actor_label()
            if label.startswith('OG61_'):
                check(label not in result, 'ambiguous labels')
                m.member(a, level)
                result[label] = a
        return result

    def verify():
        items = find()
        check(set(items) == {'OG61_'+key for key in ('Probe', 'Probe_2', 'Ball', 'Post', 'Copy', 'Cam', 'Lamp', 'Twin')},
              'expected eight test actors')
        for a in items.values():
            check('Origen61' in map(str, a.get_editor_property('tags')), 'actor missing Studio tag')
        b = m.read_bounds(items['OG61_Probe'])
        check((b['width_mm'], b['depth_mm'], b['height_mm']) == (1500, 1000, 1000), 'box dimensions')
        check((b['x_mm'], b['y_mm'], b['z_mm']) == (500, 0, 100), 'box position')
        check(m.read_bounds(items['OG61_Probe_2'])['x_mm'] == 2500, 'array placement')
        check(m.read_bounds(items['OG61_Twin'])['width_mm'] == 1000, 'duplicate native scale')
        light = items['OG61_Lamp'].get_component_by_class(ue.PointLightComponent)
        check(light.get_editor_property('intensity') == 750., 'point light intensity')
        ue.log('V64 measured probe ' + str(b))
        return items['OG61_Probe']

    if not find():
        check(len(assets) == 1 and isinstance(assets[0], ue.StaticMesh), 'select one disposable static mesh asset')
        if not confirm('Create eight test actors, then test partial rollback in this disposable map without saving?'):
            return
        result = batch(
            dict(op='box', id='Probe', position_mm=[500, 0, 100], scale_percent=[150, 100, 100]),
            dict(op='box', id='Probe_2', position_mm=[2500, 0, 100]),
            dict(op='sphere', id='Ball', position_mm=[0, 2000, 0]),
            dict(op='cylinder', id='Post', position_mm=[0, 4000, 0]),
            dict(op='mesh_copy', id='Copy', position_mm=[0, 6000, 0]),
            dict(op='camera', id='Cam', position_mm=[0, 8000, 0]),
            dict(op='light', id='Lamp', power=750, position_mm=[0, 0, 2500]),
            {'op': 'duplicate', 'id': 'Twin', 'from': 'Probe'},
            dict(op='transform', id='Twin', position_mm=[0, 10000, 0], rotation_deg=[0, 0, 90]),
            dict(op='inspect', id='Probe'))
        check(result.get('created') == 8 and result['changed'] == 1 and result['inspected'] == 1, 'scene counts')
        before = m.read_bounds(verify())
        try:
            batch(dict(op='transform', id='Probe', position_mm=[-500, 2000, 300]),
                  dict(op='sphere', id='Partial'), dict(op='box', id='Probe'))
        except ValueError:
            pass
        else:
            raise RuntimeError('Expected duplicate ID rejection and full rollback')
        check(m.read_bounds(verify()) == before, 'rollback position')
        ue.log('V64 creation and failure test passed. Undo once, check that eight actors disappear, '
               'redo once, deselect assets and run this script again to verify.')
        return

    probe = verify()
    if len(assets) == 1 and isinstance(assets[0], ue.MaterialInterface):
        if not confirm('Test exact slot rollback, then apply the selected material to test Probe slot zero?'):
            return
        c = probe.get_component_by_class(ue.StaticMeshComponent)
        before = m.overrides(c)
        try:
            batch(dict(op='paint', id='Probe'), dict(op='inspect', id='Missing'))
        except ValueError:
            pass
        else:
            raise RuntimeError('Expected missing actor rejection and full rollback')
        check(m.overrides(c) == before, 'original material overrides')
        out = batch(dict(op='paint', id='Probe'))
        check(out.get('changed') == 1 and c.get_material(0) == assets[0], 'material pass')
        ue.log('V64 material check passed. Inspect appearance, Undo and Redo, then discard the disposable map.')
    else:
        ue.log('V64 eight-actor measurements passed. Select one disposable material and run again for slot testing.')


if __name__ == '__main__':
    run()
