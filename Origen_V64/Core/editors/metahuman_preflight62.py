"""Optional Unreal local readiness check. No queue claim, edits, save or solve."""
import importlib.util
from pathlib import Path
import sys
import unreal as ue


def report(adapter):
    _, level = adapter.active()
    assets = list(ue.EditorUtilityLibrary.get_selected_assets())
    if assets:
        adapter.require(len(assets) == 1)
        asset = assets[0]
        if isinstance(asset, ue.StaticMesh):
            details = adapter.helper('metahuman_check56').inspect()
            return f"LODs {details['lod_count']}, LOD 0 vertices {details['vertices'][0]}, warnings {len(details['review_notes'])}."
        adapter.require(isinstance(asset, ue.MetaHumanIdentity) and adapter.scratch(asset))
        face = asset.find_part_of_class(ue.MetaHumanIdentityFace)
        adapter.require(face and callable(getattr(face, 'conform', None)))
        frames = adapter.neutral_frames(asset, face)
        aligned = sum(bool(f.get_editor_property('is_head_alignment_set')) for f in frames)
        return (f"Active neutral solve frames with contour data {len(frames)}, head alignment present on {aligned}. "
                "Check eye, lip and jaw landmarks manually. No solve was run.")

    actors = list(ue.get_editor_subsystem(ue.EditorActorSubsystem).get_selected_level_actors())
    adapter.require(len(actors) == 1)
    adapter.member(actors[0], level)
    parts = list(actors[0].get_components_by_class(ue.SkeletalMeshComponent))
    adapter.require(1 <= len(parts) <= 64)
    rows = []
    for i, part in enumerate(parts):
        mesh = part.get_skeletal_mesh_asset()
        if not mesh:
            rows.append(f"{i+1}. No skeletal mesh")
            continue
        rows.append(f"{i+1}. Bones {part.get_num_bones()}, LODs {part.get_num_lods()}, "
                    f"forced LOD {part.get_forced_lod()}, named morphs {len(mesh.get_all_morph_target_names())}")
    return '\n'.join(rows)


def main():
    spec = importlib.util.spec_from_file_location('origen_unreal62_readiness', Path(__file__).with_name('unreal61.py'))
    adapter = importlib.util.module_from_spec(spec)
    prior = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(adapter)
        result = report(adapter)
    except AttributeError:
        result = 'Unsupported editor or missing MetaHuman plugin API.'
    except ValueError:
        result = ('Use a scratch level and one static mesh or duplicate scratch Identity. Check initialized '
                  'capture, idle trackers, active contours and a neutral solve frame. For a rig, clear asset '
                  'selection and select one scratch actor.')
    finally:
        sys.dont_write_bytecode = prior
    ue.log('Origen local character preflight\n' + result)
    ue.EditorDialog.show_message('Origen | Local character preflight', result, ue.AppMsgType.OK)


if __name__ == '__main__':
    main()
