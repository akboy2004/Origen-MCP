"""Optional manual command inside Unreal 5.7. Not an MCP operation.
No online service request unless the operator enables it locally and confirms twice.
"""
import os
import unreal as ue

def run():
    if os.environ.get('ORIGEN_EPIC_RIG')!='allow-service':
        ue.log_warning('Service disabled. Review the data-sharing section of CHARACTER.md first.')
        return 'disabled'
    api=ue.get_editor_subsystem(ue.MetaHumanCharacterEditorSubsystem)
    editor=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    def selection():
        assets=ue.EditorUtilityLibrary.get_selected_assets()
        if editor.is_in_play_in_editor() or len(assets)!=1:raise ValueError('Select one duplicate in a scratch level')
        asset=assets[0]
        if not isinstance(asset,ue.MetaHumanCharacter) or not api.is_object_added_for_editing(asset):
            raise ValueError('Open one duplicate character for editing first')
        for obj in (asset,editor.get_current_level()):
            if not obj.get_path_name().startswith('/Game/OrigenLab/'):raise ValueError('Scratch assets only')
        return asset
    item=selection()
    path=item.get_path_name()
    def key(message):
        return ue.EditorDialog.show_message('Origen | External service',message,ue.AppMsgType.YES_NO)==ue.AppReturnType.YES
    if not key('Epic auto-rigging can transmit character data to an external service. Do you own this character and authorize sending this duplicate? '+path):
        return 'declined'
    if not key('Request a joints-only auto-rig now? Review Epic account terms and costs first. No automatic repeat.'):
        return 'declined'
    if selection()!=item or item.get_path_name()!=path:raise ValueError('Selection changed')
    params=ue.MetaHumanCharacterAutoRiggingRequestParams(rig_type=ue.MetaHumanRigType.JOINTS_ONLY,report_progress=True,blocking=False)
    try:api.request_auto_rigging(item,params)
    except Exception:
        ue.log_warning('Outcome unknown. Check the editor and service before any retry.')
        return 'uncertain'
    ue.log('Rig requested. Wait for the editor result and inspect deformation before saving.')
    return 'requested'
if __name__=='__main__':run()
