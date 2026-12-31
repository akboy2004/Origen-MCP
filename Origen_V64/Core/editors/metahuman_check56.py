"""Local read-only inventory for a selected source head mesh. No identity creation or upload."""
import unreal,json
def assess(vertices,slots):
    if type(vertices) is not list or not 1<=len(vertices)<=64 or any(type(n) is not int or n<=0 for n in vertices):
        raise ValueError('Each LOD needs a positive integer vertex count.')
    if type(slots) is not int or slots<0:raise ValueError('Invalid number of material slots.')
    notes=[]
    if not slots:notes.append('No material slots reported')
    if len(vertices)==1:notes.append('Only a source LOD is present')
    if any(b>a for a,b in zip(vertices,vertices[1:])):notes.append('Vertex count increases on a lower LOD')
    if any(b==a for a,b in zip(vertices,vertices[1:])):notes.append('Adjacent LODs have equal vertex counts')
    return dict(vertices=vertices,lod_count=len(vertices),material_slots=slots,
                retained_percent=[round(100*n/vertices[0],2) for n in vertices],review_notes=notes,
                identity_created=False,tracking_checked=False,fit_verified=False,upload_started=False)
def inspect():
    selected=unreal.EditorUtilityLibrary.get_selected_assets()
    if len(selected)!=1 or not isinstance(selected[0],unreal.StaticMesh):
        raise ValueError('Select one source Static Mesh in the Content Browser.')
    mesh=selected[0]
    subsystem=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    count=subsystem.get_lod_count(mesh)
    if type(count) is not int or not 1<=count<=64:raise ValueError('Check imported LODs first.')
    vertices=[subsystem.get_number_verts(mesh,i) for i in range(count)]
    report=assess(vertices,len(mesh.get_editor_property('static_materials')))
    unreal.log('Origen source mesh '+json.dumps(report))
    unreal.EditorDialog.show_message('Origen | local source mesh',
        f"LOD 0 vertices: {vertices[0]}\nLODs: {count}\nMaterial slots: {report['material_slots']}\n"
        +("\n".join(report["review_notes"])+"\n" if report["review_notes"] else "")+
        "Check neutral expression, eye openings, head scale, and surface continuity. Identity creation, tracking and fitting remain separate steps.",
        unreal.AppMsgType.OK)
    return report
if __name__=='__main__':inspect()
