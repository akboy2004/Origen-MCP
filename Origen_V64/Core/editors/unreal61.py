"""V64. Execute only in an isolated, saved /Game/OrigenLab/ scratch level."""
import importlib.util
import math
from pathlib import Path
import re
import sys
import unreal as ue


def helper(name):
    path = Path(__file__).resolve().with_name(name + '.py')
    spec = importlib.util.spec_from_file_location('origen_' + name, path)
    module = importlib.util.module_from_spec(spec)
    prior = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = prior
    return module


def require(ok):
    if not ok:
        raise ValueError('Check selection, scratch level, tool result and supported plugin APIs.')


def vector(values, factor):
    return ue.Vector(*[x * factor for x in values])


def rotation(values):
    return ue.Rotator(roll=values[0], pitch=values[1], yaw=values[2])


def scratch(obj):
    return obj and obj.get_path_name().startswith('/Game/OrigenLab/')


def active():
    editor = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    level = editor.get_current_level()
    require(not editor.is_in_play_in_editor() and scratch(world) and scratch(level))
    return world, level


def member(a, level):
    require(scratch(a) and a.get_level() == level)


def near(a, b, limit):
    require(all(math.isclose(getattr(a, k), getattr(b, k), abs_tol=limit, rel_tol=0)
                for k in ('x', 'y', 'z')))


def place(a, step, new):
    if new or 'position_mm' in step:
        position = vector(step.get('position_mm', [0, 0, 0]), .1)
        a.set_actor_location(position, False, True)
        near(a.get_actor_location(), position, .05)  # half a millimetre
    if new or 'rotation_deg' in step:
        angles = rotation(step.get('rotation_deg', [0, 0, 0]))
        a.set_actor_rotation(angles, True)
        # Compare axes, since conversion through quaternions can wrap Euler angles.
        for actual, expected in zip(a.get_actor_rotation().get_axes(), angles.get_axes()):
            near(actual, expected, .0001)
    if new or 'scale_percent' in step:
        scale = vector(step.get('scale_percent', [100, 100, 100]), .01)
        a.set_actor_scale3d(scale)
        near(a.get_actor_scale3d(), scale, .0001)


def read_bounds(a):
    loc = a.get_actor_location()
    _, ext = a.get_actor_bounds(False)
    return dict(width_mm=round(20*ext.x), depth_mm=round(20*ext.y), height_mm=round(20*ext.z),
                x_mm=round(10*loc.x), y_mm=round(10*loc.y), z_mm=round(10*loc.z))


def overrides(component):
    return list(component.get_editor_property('override_materials'))


def restore_slots(component, slots):
    # The effective slot-0 material can be inherited. Writing it back as an
    # override would leave the component in a different state.
    component.set_editor_property('override_materials', slots)
    require(overrides(component) == slots)


def restore_transform(a, transform):
    a.set_actor_transform(transform, False, True)
    require(a.get_actor_transform().equals(transform))


def compensate(tx, undo):
    failures = 0
    for fn, args in reversed(undo):
        try:
            fn(*args)
        except Exception:
            failures += 1
    if failures:
        # Retain the editor transaction for manual recovery.
        return dict(status='uncertain', warnings=failures)
    tx.cancel()
    return None


class Cancelled(Exception):
    pass


def scene(p, actors, recheck=lambda: None):
    context = active()
    level = context[1]
    existing = {}
    for a in actors.get_all_level_actors():
        name = a.get_actor_label()
        if name.startswith('OG61_'):
            require(name not in existing)
            existing[name] = a
    selected = list(ue.EditorUtilityLibrary.get_selected_assets())
    original_selection = list(actors.get_selected_level_actors())
    for a in original_selection:
        member(a, level)
    undo = []
    stats = dict(created=0, changed=0, inspected=0)
    primitives = {'box': 'Cube', 'sphere': 'Sphere', 'cylinder': 'Cylinder'}

    def owned(name):
        label = 'OG61_' + name
        a = existing.get(label)
        member(a, level)
        require(a.get_actor_label() == label and 'Origen61' in map(str, a.get_editor_property('tags')))
        require(not a.get_attach_parent_actor() and not a.get_attached_actors())
        require(a.get_class() in (ue.StaticMeshActor.static_class(), ue.PointLight.static_class(),
                                  ue.CameraActor.static_class()))
        return a

    def remove(a):
        member(a, level)
        require(actors.destroy_actor(a))

    def execute(s):
        op = s['op']
        require(re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,23}', s['id']) and not s.get('rgb'))
        label = 'OG61_' + s['id']
        if op in ('inspect', 'transform', 'paint'):
            a = owned(s['id'])
            if op == 'inspect':
                stats['inspected'] += 1
                stats.update(read_bounds(a))
                return
            if op == 'paint':
                require(len(selected) == 1 and isinstance(selected[0], ue.MaterialInterface))
                component = a.get_component_by_class(ue.StaticMeshComponent)
                require(component and component.get_num_materials() > 0)
                slots = overrides(component)
                undo.append((restore_slots, (component, slots)))
                component.modify()
                component.set_material(0, selected[0])
                require(component.get_material(0) == selected[0] and overrides(component)[1:] == slots[1:])
            else:
                undo.append((restore_transform, (a, a.get_actor_transform())))
                a.modify()
                a.get_editor_property('root_component').modify()
                place(a, s, False)
            stats['changed'] += 1
            return

        require(label not in existing)
        pos = vector(s.get('position_mm', [0, 0, 0]), .1)
        rot = rotation(s.get('rotation_deg', [0, 0, 0]))
        slots = None
        if op in ('camera', 'light'):
            a = actors.spawn_actor_from_class(ue.CameraActor if op == 'camera' else ue.PointLight, pos, rot)
        else:
            if op == 'mesh_copy':
                require(len(selected) == 1)
                mesh = selected[0]
            elif op == 'duplicate':
                # Copy just the static mesh and its overrides. Never clone attached
                # actors, gameplay scripts or arbitrary editor components.
                source = owned(s['from']).get_component_by_class(ue.StaticMeshComponent)
                require(source)
                mesh = source.get_editor_property('static_mesh')
                slots = overrides(source)
            else:
                require(op in primitives)
                mesh = ue.load_asset('/Engine/BasicShapes/' + primitives[op])
            require(isinstance(mesh, ue.StaticMesh))
            a = actors.spawn_actor_from_object(mesh, pos, rot)
        require(a)
        undo.append((remove, (a,)))
        member(a, level)
        require(active() == context)
        expected = ue.CameraActor if op == 'camera' else ue.PointLight if op == 'light' else ue.StaticMeshActor
        require(a.get_class() == expected.static_class())
        a.modify()
        a.set_actor_label(label)
        a.set_editor_property('tags', list(a.get_editor_property('tags')) + [ue.Name('Origen61')])
        existing[label] = a
        owned(s['id'])
        if slots is not None:
            target = a.get_component_by_class(ue.StaticMeshComponent)
            target.modify()
            restore_slots(target, slots)
        if op == 'light':
            light = a.get_component_by_class(ue.PointLightComponent)
            require(light)
            light.modify()
            value = float(s.get('power', 1000))
            light.set_editor_property('intensity', value)
            require(math.isclose(light.get_editor_property('intensity'), value, rel_tol=.00001))
        place(a, s, True)
        stats['created'] += 1

    require(1 <= len(p['steps']) <= 64)
    try:
        with ue.ScopedSlowTask(len(p['steps']), 'Origen reviewed scene') as progress:
            progress.make_dialog_delayed(.5, True)
            with ue.ScopedEditorTransaction('Origen Studio scene batch') as tx:
                try:
                    for step in p['steps']:
                        progress.enter_progress_frame(1)
                        if progress.should_cancel():
                            raise Cancelled()
                        recheck()
                        require(active() == context)
                        if step['op'] in ('mesh_copy', 'paint'):
                            require(list(ue.EditorUtilityLibrary.get_selected_assets()) == selected)
                        execute(step)
                    if progress.should_cancel():
                        raise Cancelled()
                    require(active() == context)
                except Exception as error:
                    partial = compensate(tx, undo)
                    if partial:
                        return partial
                    if isinstance(error, Cancelled):
                        return dict(status='declined')
                    raise
    finally:
        if active() == context and list(actors.get_selected_level_actors()) != original_selection:
            actors.set_selected_level_actors(original_selection)
    stats['status'] = 'applied' if stats['created'] + stats['changed'] else 'inspected'
    return stats


def neutral_frames(identity, face):
    require(not identity.is_frame_tracking_pipeline_processing() and not identity.is_auto_rigging_in_progress())
    frames = []
    for pose in face.get_poses():
        if pose.get_editor_property('pose_type') != ue.IdentityPoseType.NEUTRAL:
            continue
        require(pose.is_capture_data_valid())
        for frame in pose.get_editor_property('promoted_frames'):
            if frame.get_editor_property('use_to_solve'):
                require(frame.frame_contours_contain_active_data())
                frames.append(frame)
    require(frames)
    return frames


def conform(identity, recheck=lambda: None):
    require(scratch(identity) and isinstance(identity, ue.MetaHumanIdentity))
    face = identity.find_part_of_class(ue.MetaHumanIdentityFace)
    require(face and callable(getattr(face, 'conform', None)))
    frames = neutral_frames(identity, face)
    if ue.EditorDialog.show_message('Origen | Identity Solve',
            f'{len(frames)} neutral solve frame(s) with active contours. Confirm the selected scratch Identity '
            'is a duplicate. Inspect eye and mouth contours first. This can change in-memory fitting data. '
            'No auto-rig, upload or save is requested. Solve locally now?',
            ue.AppMsgType.YES_NO) != ue.AppReturnType.YES:
        return dict(status='declined')
    recheck()
    require(identity.find_part_of_class(ue.MetaHumanIdentityFace) == face and neutral_frames(identity, face) == frames)
    success = ue.IdentityErrorCode.NONE
    with ue.ScopedEditorTransaction('Origen local identity solve'):
        identity.modify()
        face.modify()
        try:
            code = face.conform()
            if code == success and face.get_editor_property('is_conformed'):
                # Running the solver cannot establish visual fit. Missing head alignment needs manual inspection.
                if all(f.get_editor_property('is_head_alignment_set') for f in frames):
                    return dict(status='applied', changed=1)
        except Exception:
            pass
        return dict(status='uncertain', warnings=1)


def identity_progress(identity, advance, verify):
    """Inspect state from the actual Identity, then advance by at most one reviewed stage."""
    verify()
    require(scratch(identity) and isinstance(identity,ue.MetaHumanIdentity))
    if identity.is_auto_rigging_in_progress() or identity.is_frame_tracking_pipeline_processing():
        return dict(status='busy',next_stage='wait')
    face=identity.find_part_of_class(ue.MetaHumanIdentityFace)
    if not face:
        return dict(status='inspected',next_stage='add_face',warnings=1)
    conformed=bool(face.get_editor_property('is_conformed'))
    poses=[p for p in face.get_poses() if p.get_editor_property('pose_type')==ue.IdentityPoseType.NEUTRAL]
    if len(poses)!=1 or not poses[0].is_capture_data_valid():
        return dict(status='inspected',next_stage='review_neutral_capture',warnings=1)
    frames=list(poses[0].get_editor_property('promoted_frames'))
    require(len(frames)<=64)
    solve=[f for f in frames if f.get_editor_property('use_to_solve')]
    tracked=[f for f in solve if f.frame_contours_contain_active_data()]
    aligned=sum(bool(f.get_editor_property('is_head_alignment_set')) for f in tracked)
    stage='review_frames'
    if conformed:
        stage='inspect_fit' if solve and len(solve)==aligned else 'inspect_alignment'
    elif len(solve)==len(frames)==1 and not tracked and solve[0].can_track():
        stage='track_neutral'
    elif solve and len(solve)==len(tracked):
        stage='conform_identity'
    if advance and stage in ('track_neutral','conform_identity'):
        def still_selected():
            verify()
            require(identity.find_part_of_class(ue.MetaHumanIdentityFace)==face and
                    not face.get_editor_property('is_conformed') and
                    list(poses[0].get_editor_property('promoted_frames'))==frames and
                    not identity.is_auto_rigging_in_progress() and not identity.is_frame_tracking_pipeline_processing())
        still_selected()
        if stage=='track_neutral':return helper('character63').track(ue,identity,still_selected)
        return conform(identity,still_selected)
    return dict(status='inspected',next_stage=stage,frames=len(frames),enabled=len(solve),
                tracked=len(tracked),aligned=aligned,conformed=conformed,
                warnings=int(stage in ('review_frames','inspect_alignment')))


def character(p, actors, recheck=lambda: None):
    context = active()
    op = p['action']
    if op == 'source_report':
        data = helper('metahuman_check56').inspect()
        return dict(status='inspected', vertices=data['vertices'][0], lods=data['lod_count'],
                    materials=data['material_slots'], warnings=len(data['review_notes']))
    if op in ('track_neutral','fit_template'):
        assets=list(ue.EditorUtilityLibrary.get_selected_assets())
        def check_selection():
            recheck()
            require(active()==context and assets==list(ue.EditorUtilityLibrary.get_selected_assets()))
            require(assets and all(scratch(item) for item in assets))
        check_selection()
        module=helper('character63')
        if op=='fit_template':return module.fit(ue,assets,check_selection)
        require(len(assets)==1 and isinstance(assets[0],ue.MetaHumanIdentity))
        return module.track(ue,assets[0],check_selection)
    if op in ('conform_identity','identity_progress','prepare_identity'):
        if not all(hasattr(ue, n) for n in ('MetaHumanIdentity', 'MetaHumanIdentityFace', 'IdentityErrorCode')):
            return dict(status='unsupported')
        assets = list(ue.EditorUtilityLibrary.get_selected_assets())
        require(len(assets) == 1)

        def verify():
            recheck()
            require(active() == context and list(ue.EditorUtilityLibrary.get_selected_assets()) == assets)
        if op!='conform_identity':
            return identity_progress(assets[0],op=='prepare_identity',verify)
        return conform(assets[0], verify)
    choice = list(actors.get_selected_level_actors())
    require(len(choice) == 1)
    member(choice[0], context[1])
    components = list(choice[0].get_components_by_class(ue.SkeletalMeshComponent))
    require(1 <= len(components) <= 64)
    stats = dict(status='inspected', components=len(components), bones=sum(c.get_num_bones() for c in components),
                 materials=sum(c.get_num_materials() for c in components))
    if op == 'rig_report':
        return stats
    require(op in ('preview_lod', 'preview_morph'))
    lod = op == 'preview_lod'
    desired = p['lod'] if lod else p['weight_percent'] * .01
    changes = []

    def current(c):
        return c.get_forced_lod() if lod else c.get_morph_target(p['name'])

    def apply(c, value):
        if lod:
            c.set_forced_lod(value)
        else:
            c.set_morph_target(p['name'], value)
        require(math.isclose(current(c), value, abs_tol=.00001))

    for c in components:
        if lod:
            if desired and c.get_num_lods() < desired:
                continue
        else:
            mesh = c.get_skeletal_mesh_asset()
            if not mesh or p['name'] not in mesh.get_all_morph_target_names():
                continue
        changes.append((c, current(c)))
    require(changes)
    undo = []
    with ue.ScopedEditorTransaction('Origen character preview') as tx:
        try:
            for c, old in changes:
                recheck()
                require(active() == context and list(actors.get_selected_level_actors()) == choice)
                member(choice[0], context[1])
                c.modify()
                undo.append((apply, (c, old)))
                apply(c, desired)
        except Exception:
            partial = compensate(tx, undo)
            if partial:
                return partial
            raise
    stats.update(status='applied', changed=len(changes), warnings=len(components)-len(changes))
    return stats


def main():
    context = active()
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    link = helper('link61').Link()
    p, pin = link.claim('unreal')
    result = dict(status='declined')
    try:
        assets = list(ue.EditorUtilityLibrary.get_selected_assets())
        selection = list(actors.get_selected_level_actors())
        action = p.get('action') or str(len(p['steps'])) + ' scene operations'
        if ue.EditorDialog.show_message('Origen Studio',
                'Check your active test level, selection and the approved plan in STUDIO.cmd.\n' +
                action + '\nSHA-256 ' + pin + '\nApply this job now?', ue.AppMsgType.YES_NO) != ue.AppReturnType.YES:
            return
        link.check()
        require(active() == context and assets == list(ue.EditorUtilityLibrary.get_selected_assets())
                and selection == list(actors.get_selected_level_actors()))
        result = character(p, actors, link.check) if 'action' in p else scene(p, actors, link.check)
    except AttributeError:
        result = dict(status='unsupported')
        ue.log_warning('Check installed Unreal plugins and API version. Inspect for partial changes.')
    except Exception:
        result = dict(status='uncertain')
        raise
    finally:
        try:
            link.finish(**result)
        except Exception:
            ue.log_warning('Result unconfirmed. Check your test level before retrying.')


if __name__ == '__main__':
    main()
