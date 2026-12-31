#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.Rendering;
using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;

// Put this file in Assets/Editor. Nothing runs at project load. Never writes project files.
public static class OrigenStudio61 {
    [Serializable] class Session { public int port; public string token; }
    [Serializable] class CheckReply { public bool active; }
    [Serializable] internal class Step { public string op,id,from,rgb; public int[] position_mm,rotation_deg,scale_percent; public int power; }
    [Serializable] internal class Plan { public string engine; public Step[] steps; }
    [Serializable] class Job { public string id,claim,pin; public Plan plan; }
    [Serializable] internal class Result {
        public string status;
        public int created,changed,inspected,vertices,triangles,materials,width_mm,height_mm,depth_mm,x_mm,y_mm,z_mm;
    }
    [Serializable] class Receipt { public string id,claim; public Result result; }
    static Scene lab;
    static HashSet<GameObject> cylinders=new HashSet<GameObject>();
    static Dictionary<string,GameObject> made = new Dictionary<string,GameObject>();
    static void Require(bool ok) { if(!ok) throw new InvalidOperationException("Verify the Studio job, object IDs and active test scene."); }
    static bool Idle() { return !EditorApplication.isCompiling && !EditorApplication.isUpdating && !EditorApplication.isPlayingOrWillChangePlaymode && PrefabStageUtility.GetCurrentPrefabStage()==null; }

    static void CheckLab() {
        Require(Idle() && lab.IsValid() && lab.isLoaded && String.IsNullOrEmpty(lab.path) && SceneManager.GetActiveScene()==lab);
    }
    static void PlayModeChanged(PlayModeStateChange state) {
        if(state==PlayModeStateChange.ExitingEditMode)Forget(lab);
    }
    static void Unsubscribe() {
        EditorSceneManager.sceneClosed-=Forget;
        EditorSceneManager.sceneSaved-=Forget;
        EditorApplication.playModeStateChanged-=PlayModeChanged;
    }
    static void Forget(Scene closed) {
        if(closed!=lab)return;
        Unsubscribe();
        lab=default(Scene);
        made.Clear();cylinders.Clear();
    }
    [MenuItem("Tools/Origen/New Studio test scene")]
    public static void NewLab() {
        Require(Idle());
        if(lab.IsValid() && lab.isLoaded && String.IsNullOrEmpty(lab.path)) {
            Require(SceneManager.SetActiveScene(lab));return;
        }
        // Never recover authority by searching for names after scene close, save or reload.
        Unsubscribe();
        lab=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Additive);
        Require(SceneManager.SetActiveScene(lab)); made.Clear();cylinders.Clear();
        EditorSceneManager.sceneClosed+=Forget;
        EditorSceneManager.sceneSaved+=Forget;
        EditorApplication.playModeStateChanged+=PlayModeChanged;
        CheckLab();
    }

    static string Post(Session s,string action,string json) {
        var req=(HttpWebRequest)WebRequest.Create("http://127.0.0.1:"+s.port+"/native/"+action);
        req.AllowAutoRedirect=false;req.Proxy=null;req.Timeout=5000;req.ReadWriteTimeout=5000;
        req.Method="POST";req.ContentType="application/json";req.KeepAlive=false;
        req.Headers[HttpRequestHeader.Authorization]="Bearer "+s.token;
        var b=Encoding.UTF8.GetBytes(json);req.ContentLength=b.Length;
        using(var w=req.GetRequestStream()) w.Write(b,0,b.Length);
        using(var reply=(HttpWebResponse)req.GetResponse())
        using(var stream=reply.GetResponseStream())
        using(var r=new StreamReader(stream,Encoding.UTF8)) {
            Require(reply.StatusCode==HttpStatusCode.OK);
            var buffer=new char[65537];int n=r.ReadBlock(buffer,0,buffer.Length);
            Require(n>0 && n<65537);
            return new string(buffer,0,n);
        }
    }
    static Session GetSession() {
        var home=Application.platform==RuntimePlatform.WindowsEditor ?
           Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData) :
           Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        Require(!String.IsNullOrEmpty(home) && Path.IsPathRooted(home));
        var f=new FileInfo(Path.Combine(home,"OrigenMCP-V64","Queue","studio61.json"));
        Require(f.Exists && f.Length<1024 && (f.Attributes&FileAttributes.ReparsePoint)==0 &&
           (f.Directory.Attributes&FileAttributes.ReparsePoint)==0 && (f.Directory.Parent.Attributes&FileAttributes.ReparsePoint)==0);
        var s=JsonUtility.FromJson<Session>(File.ReadAllText(f.FullName));
        Require(s.port>=1024 && s.port<=65535 && Regex.IsMatch(s.token??"",@"\A[a-f0-9]{64}\z"));
        return s;
    }
    static bool Has(int[] a) { return a!=null && a.Length==3; }
    static Vector3 V(int[] a) { return new Vector3(a[0],a[1],a[2]); }
    static GameObject Owned(string name) {
        GameObject o;
        Require(made.TryGetValue(name,out o) && o && o.scene==lab && o.transform.parent==null &&
            o.transform.childCount==0 && o.name=="OG61_"+name && !EditorUtility.IsPersistent(o));
        Require(Array.FindAll(lab.GetRootGameObjects(),x=>x.name==o.name).Length==1);
        return o;
    }
    static Shader Lit() {
        // Installed packages can make all three shaders discoverable at once.
        var pipeline=GraphicsSettings.currentRenderPipeline;
        var kind=pipeline ? pipeline.GetType().Name : "";
        string name;
        switch(kind) {
            case "HDRenderPipelineAsset": name="HDRP/Lit";break;
            case "UniversalRenderPipelineAsset": name="Universal Render Pipeline/Lit";break;
            case "": name="Standard";break;
            default: throw new InvalidOperationException("Unsupported render pipeline for Studio paint.");
        }
        var shader=Shader.Find(name);
        Require(shader && shader.isSupported);return shader;
    }
    static Material Swatch(string hex,Dictionary<string,Material> palette) {
        Material m;
        if(palette.TryGetValue(hex,out m))return m;
        Color color;Require(ColorUtility.TryParseHtmlString("#"+hex,out color));
        m=new Material(Lit()) { name="OG61_"+hex };
        Undo.RegisterCreatedObjectUndo(m,"Create Studio material");
        Undo.RegisterCompleteObjectUndo(m,"Studio colour");
        var key=m.HasProperty("_BaseColor") ? "_BaseColor" : "_Color";
        Require(m.HasProperty(key));m.SetColor(key,color);
        palette.Add(hex,m);
        return m;
    }
    static void Paint(GameObject o,string hex,Dictionary<string,Material> palette) {
        var l=o.GetComponent<Light>();
        if(l) {
            Color color;Require(ColorUtility.TryParseHtmlString("#"+hex,out color));
            Undo.RegisterCompleteObjectUndo(l,"Light color");l.color=color;return;
        }
        var r=o.GetComponent<MeshRenderer>();Require(r);
        var slots=r.sharedMaterials;
        Require(slots.Length>0);
        slots[0]=Swatch(hex,palette);
        Undo.RegisterCompleteObjectUndo(r,"Assign material");
        r.sharedMaterials=slots;
    }
    internal static Mesh SelectedMesh() {
        Require(Selection.objects.Length==1);
        var mesh=Selection.activeObject as Mesh;
        if(!mesh) {
            var filter=Selection.activeObject as MeshFilter;
            if(!filter && Selection.activeGameObject)filter=Selection.activeGameObject.GetComponent<MeshFilter>();
            Require(filter);mesh=filter.sharedMesh;
        }
        Require(mesh);return mesh;
    }
    static int Millimetres(float value) {
        return checked((int)Math.Round((double)value*1000));
    }
    static void Inspect(GameObject o,Result r) {
        r.inspected++;var f=o.GetComponent<MeshFilter>();var mr=o.GetComponent<Renderer>();
        if(f && f.sharedMesh) {
            var m=f.sharedMesh;r.vertices=checked(r.vertices+m.vertexCount);
            for(int i=0;i<m.subMeshCount;i++)if(m.GetTopology(i)==MeshTopology.Triangles)r.triangles=checked(r.triangles+(int)(m.GetIndexCount(i)/3));
        }
        var d=mr ? mr.bounds.size : Vector3.zero;
        r.width_mm=Millimetres(d.x);r.height_mm=Millimetres(d.y);r.depth_mm=Millimetres(d.z);
        if(mr)r.materials+=mr.sharedMaterials.Length;
        var p=o.transform.position;
        r.x_mm=Millimetres(p.x);r.y_mm=Millimetres(p.y);r.z_mm=Millimetres(p.z);
    }
    static void CopyMesh(GameObject o,Mesh mesh,GameObject source,Dictionary<string,Material> palette,
                         ref int vertices,ref long indices) {
        Require(mesh && mesh.vertexCount>0 && mesh.subMeshCount>0 && mesh.subMeshCount<=256);
        vertices=checked(vertices+mesh.vertexCount);
        for(int i=0;i<mesh.subMeshCount;i++)indices+=mesh.GetIndexCount(i);
        Require(vertices<=1000000 && indices<=6000000);
        var clone=UnityEngine.Object.Instantiate(mesh);
        clone.name=o.name+"_Mesh";
        Undo.RegisterCreatedObjectUndo(clone,"Copy Studio geometry");
        var filter=Undo.AddComponent<MeshFilter>(o);
        Undo.RegisterCompleteObjectUndo(filter,"Assign Studio geometry");
        filter.sharedMesh=clone;
        var renderer=Undo.AddComponent<MeshRenderer>(o);
        var slots=source ? source.GetComponent<MeshRenderer>().sharedMaterials : new Material[mesh.subMeshCount];
        Require(slots.Length==mesh.subMeshCount);
        for(int i=0;i<slots.Length;i++)if(!slots[i])slots[i]=Swatch("999999",palette);
        Undo.RegisterCompleteObjectUndo(renderer,"Assign Studio materials");
        renderer.sharedMaterials=slots;
    }
    internal static Result Run(Plan p,Mesh selected) {
        CheckLab();
        Require(p!=null && p.engine=="unity" && p.steps!=null && p.steps.Length>0 && p.steps.Length<=64);
        var r=new Result();
        var previous=new Dictionary<string,GameObject>(made);
        var oldCylinders=new HashSet<GameObject>(cylinders);
        var palette=new Dictionary<string,Material>();
        int vertices=0;long indices=0;
        Undo.IncrementCurrentGroup();int group=Undo.GetCurrentGroup();Undo.SetCurrentGroupName("Origen Studio batch");
        try {
            foreach(var s in p.steps) {
                CheckLab();
                Require(Regex.IsMatch(s.id??"",@"\A[A-Za-z][A-Za-z0-9_]{0,23}\z"));
                GameObject o;
                bool create=s.op!="transform" && s.op!="paint" && s.op!="inspect";
                if(!create) {
                    o=Owned(s.id);
                    if(s.op=="inspect") {Inspect(o,r);continue;}
                    r.changed++;
                } else {
                    Require((!made.ContainsKey(s.id)||!made[s.id]) && !Array.Exists(lab.GetRootGameObjects(),x=>x.name=="OG61_"+s.id));
                    bool primitive=s.op=="box" || s.op=="sphere" || s.op=="cylinder";
                    if(s.op=="box")o=GameObject.CreatePrimitive(PrimitiveType.Cube);
                    else if(s.op=="sphere")o=GameObject.CreatePrimitive(PrimitiveType.Sphere);
                    else if(s.op=="cylinder")o=GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                    else { Require(s.op=="light"||s.op=="camera"||s.op=="mesh_copy"||s.op=="duplicate");o=new GameObject(); }
                    o.name="OG61_"+s.id;
                    Undo.RegisterCreatedObjectUndo(o,"Create Studio object");
                    Require(o.scene==lab);
                    made[s.id]=o;r.created++;
                    if(s.op=="cylinder")cylinders.Add(o);
                    if(primitive && String.IsNullOrEmpty(s.rgb))Paint(o,"999999",palette);
                    if(s.op=="light") {
                        var l=Undo.AddComponent<Light>(o);
                        Undo.RegisterCompleteObjectUndo(l,"Point light");l.type=LightType.Point;
                        l.intensity=s.power>0?s.power:10;
                    }
                    if(s.op=="camera") {
                        var c=Undo.AddComponent<Camera>(o);
                        Undo.RegisterCompleteObjectUndo(c,"Disable test camera");c.enabled=false;
                    }
                    if(s.op=="duplicate"||s.op=="mesh_copy") {
                        var src=s.op=="duplicate"?Owned(s.from):null;
                        Mesh mesh=selected;
                        if(src) {
                            var mf=src.GetComponent<MeshFilter>();Require(mf && src.GetComponent<MeshRenderer>());
                            mesh=mf.sharedMesh;
                            if(cylinders.Contains(src))cylinders.Add(o);
                        }
                        CopyMesh(o,mesh,src,palette,ref vertices,ref indices);
                    }
                }
                if(create || s.op=="transform") {
                    Undo.RegisterCompleteObjectUndo(o.transform,"Studio placement");
                    if(Has(s.position_mm))o.transform.position=V(s.position_mm)*.001f;
                    if(Has(s.rotation_deg))o.transform.rotation=Quaternion.Euler(V(s.rotation_deg));
                    if(create || Has(s.scale_percent)) {
                        var scale=Has(s.scale_percent)?V(s.scale_percent)*.01f:Vector3.one;
                        if(cylinders.Contains(o))scale.y*=.5f;
                        o.transform.localScale=scale;
                    }
                }
                if(!String.IsNullOrEmpty(s.rgb))Paint(o,s.rgb,palette);
                CheckLab();
            }
            Undo.FlushUndoRecordObjects();Undo.CollapseUndoOperations(group);
            r.status=r.created+r.changed>0?"applied":"inspected";SceneView.RepaintAll();return r;
        } catch {
            made=previous;cylinders=oldCylinders;
            try {Undo.FlushUndoRecordObjects();Undo.RevertAllDownToGroup(group);}
            catch {Forget(lab);throw new InvalidOperationException("Undo uncertain. Inspect the lab and start a new one.");}
            throw;
        } finally {Undo.IncrementCurrentGroup();}
    }
    [MenuItem("Tools/Origen/Apply reviewed Studio job")]
    public static void Apply() {
        CheckLab();
        var session=GetSession();
        var job=JsonUtility.FromJson<Job>(Post(session,"claim","{\"engine\":\"unity\"}"));
        var receipt=new Receipt{id=job.id,claim=job.claim,result=new Result{status="failed"}};
        try {
            Require(job.plan.engine=="unity" && job.plan.steps.Length>0 && job.plan.steps.Length<=64);
            bool copy=Array.Exists(job.plan.steps,step=>step.op=="mesh_copy");
            var mesh=copy ? SelectedMesh() : null;
            if(!EditorUtility.DisplayDialog("Origen Studio",job.plan.steps.Length+" steps in the Studio test scene."+ (mesh ? "\nCopy selected mesh: "+mesh.name : "")+"\nCheck plan SHA-256 in STUDIO.cmd\n"+job.pin,"Apply","Cancel")) {receipt.result.status="declined";return;}
            Require(!copy || (mesh && SelectedMesh()==mesh));
            Require(JsonUtility.FromJson<CheckReply>(Post(session,"check",JsonUtility.ToJson(receipt))).active);
            receipt.result.status="uncertain";
            receipt.result=Run(job.plan,mesh);
        } finally {
            try {Post(session,"result",JsonUtility.ToJson(receipt));}
            catch { Debug.LogWarning("Origen could not confirm delivery. Inspect the scene before retrying."); }
        }
    }
}
#endif
