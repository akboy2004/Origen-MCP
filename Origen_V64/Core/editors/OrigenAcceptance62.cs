#if UNITY_EDITOR
using System;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.Rendering;
using UnityEditor;
using UnityEditor.SceneManagement;
using Step = OrigenStudio61.Step;
using Plan = OrigenStudio61.Plan;

// Optional. Put beside OrigenStudio61.cs in Assets/Editor of a disposable Unity 6 project.
// No file writes, network access or queued jobs. The fixture exercises the expanded editor plan.
public static class OrigenAcceptance62 {
    static void Check(bool value, string message) {
        if(!value)throw new InvalidOperationException("V64 Unity fixture: "+message);
    }
    static GameObject Find(Scene scene, string id) {
        return Array.Find(scene.GetRootGameObjects(), x=>x.name=="OG61_"+id);
    }
    static Plan Steps(params Step[] steps) {
        return new Plan { engine="unity",steps=steps };
    }
    static void Reject(Plan p) {
        try { OrigenStudio61.Run(p,null); }
        catch(InvalidOperationException) { return; }
        throw new InvalidOperationException("V64 Unity fixture: expected safe rejection");
    }
    static Mesh Input() {
        var m=new Mesh { name="Synthetic two slot mesh" };
        m.vertices=new[]{Vector3.zero,Vector3.right,Vector3.up,Vector3.right+Vector3.up};
        m.subMeshCount=2;
        m.SetTriangles(new[]{0,2,1},0);
        m.SetTriangles(new[]{1,2,3},1);
        m.RecalculateNormals();
        m.RecalculateBounds();
        return m;
    }

    [MenuItem("Tools/Origen/Acceptance/1 - Test disposable HDRP lab")]
    public static void Run() {
        var pipeline=GraphicsSettings.currentRenderPipeline;
        Check(pipeline && pipeline.GetType().Name=="HDRenderPipelineAsset","open a Unity 6 HDRP project");
        var original=SceneManager.GetActiveScene();
        Check(SceneManager.sceneCount==1 && !original.isDirty && !EditorApplication.isPlayingOrWillChangePlaymode,
              "use one clean scene in a separate test project");
        if(!EditorUtility.DisplayDialog("Origen test only",
            "Use a disposable project. This creates a temporary additive lab and exercises Undo and Redo. No save.",
            "Run test","Cancel"))return;
        var previous=Selection.objects;
        var source=Input();
        var count=original.rootCount;
        try {
            OrigenStudio61.NewLab();
            var lab=SceneManager.GetActiveScene();
            Check(lab!=original && lab.rootCount==0,"fresh additive scene");
            Selection.activeObject=source;
            Check(OrigenStudio61.SelectedMesh()==source,"selected Mesh");
            var plan=Steps(
                new Step {op="box",id="Array",position_mm=new[]{500,10,-250}},
                new Step {op="box",id="Array_2",position_mm=new[]{1500,10,-250}},
                new Step {op="sphere",id="Ball"},
                new Step {op="cylinder",id="Post"},
                new Step {op="light",id="Lamp",power=125,rgb="ffffff"},
                new Step {op="camera",id="Cam"},
                new Step {op="mesh_copy",id="Copy"},
                new Step {op="duplicate",id="PostCopy",from="Post"},
                new Step {op="transform",id="PostCopy",position_mm=new[]{250,120,-50},scale_percent=new[]{100,150,100}},
                new Step {op="paint",id="Copy",rgb="ff0000"},
                new Step {op="inspect",id="PostCopy"});
            var result=OrigenStudio61.Run(plan,source);
            Check(result.created==8 && result.changed==2 && result.inspected==1,"operation counts");
            Check(result.height_mm==1500 && result.x_mm==250 && result.y_mm==120 && result.z_mm==-50,"cylinder conversion");
            Check(Mathf.Approximately(Find(lab,"Array_2").transform.position.x-Find(lab,"Array").transform.position.x,1f),
                  "expanded array spacing");
            Check(Find(lab,"Array").GetComponent<BoxCollider>() && Find(lab,"Ball").GetComponent<SphereCollider>()
                && Find(lab,"Post").GetComponent<Collider>(),"primitive colliders");
            Check(!Find(lab,"Cam").GetComponent<Camera>().enabled,"camera disabled");
            var light=Find(lab,"Lamp").GetComponent<Light>();
            Check(light.type==LightType.Point && Mathf.Approximately(light.intensity,125f),"point light");
            var copy=Find(lab,"Copy");
            Selection.activeGameObject=copy;
            var mesh=OrigenStudio61.SelectedMesh();
            Check(mesh!=source && mesh.vertexCount==4 && !copy.GetComponent<Collider>(),"independent mesh-only copy");
            Check(Find(lab,"Post").GetComponent<MeshFilter>().sharedMesh!=Find(lab,"PostCopy").GetComponent<MeshFilter>().sharedMesh,
                  "duplicate mesh isolation");
            var mats=copy.GetComponent<MeshRenderer>().sharedMaterials;
            Check(mats.Length==2 && mats[0]!=mats[1] && mats[0].shader.name=="HDRP/Lit" &&
                  mats[0].GetColor("_BaseColor").r>.99f && mats[0].GetColor("_BaseColor").g<.01f,"HDRP material slots");
            Check(source.vertexCount==4 && source.subMeshCount==2 && source.vertices[0]==Vector3.zero,"source preserved");
            Reject(Steps(new Step {op="transform",id="Copy",position_mm=new[]{1000,2000,3000}},
                         new Step {op="box",id="Partial"},new Step {op="box",id="Partial"}));
            Check(!Find(lab,"Partial") && copy.transform.position==Vector3.zero && lab.rootCount==8,"partial rollback");
            Check(SceneManager.SetActiveScene(original),"switch scenes");
            Reject(Steps(new Step {op="inspect",id="Copy"}));
            Check(SceneManager.SetActiveScene(lab),"return to lab");
            Undo.PerformUndo();
            Check(lab.rootCount==0 && !mesh && !mats[0],"grouped undo including generated resources");
            Undo.PerformRedo();
            Check(lab.rootCount==8 && Find(lab,"Copy").GetComponent<MeshFilter>().sharedMesh &&
                  Find(lab,"Copy").GetComponent<MeshRenderer>().sharedMaterials[0],"redo resources");
            Check(original.rootCount==count && !original.isDirty,"original scene preserved");
            Debug.Log("V64 Unity fixture passed. Inspect visuals, then request the manual reload test.");
        } finally {
            Selection.objects=previous;
            UnityEngine.Object.DestroyImmediate(source);
        }
    }

    [MenuItem("Tools/Origen/Acceptance/2 - Request domain reload")]
    public static void RequestReload() {
        var lab=SceneManager.GetActiveScene();
        Check(String.IsNullOrEmpty(lab.path) && Find(lab,"PostCopy") && Find(lab,"Array_2"),"run lab fixture first");
        if(EditorUtility.DisplayDialog("Origen test only","Reload scripts in this disposable project?", "Reload","Cancel"))
            EditorUtility.RequestScriptReload();
    }

    [MenuItem("Tools/Origen/Acceptance/3 - Verify reload isolation")]
    public static void VerifyReload() {
        var old=SceneManager.GetActiveScene();
        Check(Find(old,"PostCopy") && Find(old,"Array_2"),"activate previous test lab");
        Reject(Steps(new Step {op="inspect",id="PostCopy"}));
        OrigenStudio61.NewLab();
        var fresh=SceneManager.GetActiveScene();
        Check(fresh!=old && fresh.rootCount==0,"previous scene must not be reacquired");
        var unrelated=new GameObject("OG61_PostCopy");
        try {
            Reject(Steps(new Step {op="inspect",id="PostCopy"}));
            Check(unrelated && Find(old,"PostCopy"),"unrelated scene objects preserved");
        } finally { UnityEngine.Object.DestroyImmediate(unrelated); }
        Debug.Log("V64 Unity fixture passed reload isolation. Discard both scratch labs.");
    }
}
#endif
