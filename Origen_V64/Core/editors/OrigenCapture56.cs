#if UNITY_EDITOR
using System;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;

// Place in Assets/Editor of an isolated test project. Never runs on load.
public static class OrigenCapture56
{
    [Serializable] private class Plan { public string color, engine, shape, job; public int size_mm; }
    private static string Digest(byte[] b)
    {
        using (SHA256 h = SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(b)).Replace("-", "").ToLowerInvariant();
    }
    private static void NewFile(string file, byte[] b)
    {
        using (var stream = new FileStream(file, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            stream.Write(b, 0, b.Length);
    }
    [MenuItem("Tools/Origen/Capture V56 preview")]
    public static void Capture()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode || EditorApplication.isCompiling || EditorApplication.isUpdating)
            throw new InvalidOperationException("Use an idle disposable project.");
        var file = EditorUtility.OpenFilePanel("Select the reviewed job plan.json", "", "json");
        if (String.IsNullOrEmpty(file)) return;
        var f = new FileInfo(file);
        if (!f.Exists || f.Length > 512 || f.Name != "plan.json" || f.Directory == null ||
            !Regex.IsMatch(f.Directory.Name, @"\Ajob-[0-9a-f]{32}\z") ||
            (f.Attributes & FileAttributes.ReparsePoint) != 0 || (f.Directory.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException("Select a local plan inside the approved job directory.");
        var bytes = File.ReadAllBytes(file);
        string raw = new UTF8Encoding(false,true).GetString(bytes);
        var p = JsonUtility.FromJson<Plan>(raw);
        if (p == null || p.job != f.Directory.Name.Substring(4) || p.engine != "unity" || (p.shape != "cube" && p.shape != "sphere") ||
            !Regex.IsMatch(p.color ?? "", @"\A[0-9a-f]{6}\z") || p.size_mm < 50 || p.size_mm > 5000)
            throw new InvalidDataException("Invalid preview parameters.");
        string size = p.size_mm.ToString(CultureInfo.InvariantCulture);
        if (raw != "{\"color\":\"" + p.color + "\",\"engine\":\"unity\",\"job\":\"" + p.job + "\",\"shape\":\"" + p.shape + "\",\"size_mm\":" + size + "}")
            throw new InvalidDataException("Noncanonical plan.");
        string pin = Digest(bytes);
        string output = Path.Combine(f.DirectoryName, "capture.png");
        string receipt = Path.Combine(f.DirectoryName, "capture.json");
        if (File.Exists(output) || File.Exists(receipt)) throw new IOException("Existing output preserved.");
        if (!EditorUtility.DisplayDialog("Review local Origen request",
            $"{p.shape}  {size} mm  #{p.color}\n{pin}\nCompare with REVIEW.cmd. Render only this primitive into the selected job folder?",
            "Render","Cancel")) return;
        var preview = new PreviewRenderUtility();
        Texture2D image = null;
        GameObject obj = null;
        byte[] captured;
        try
        {
            obj = GameObject.CreatePrimitive(p.shape=="cube" ? PrimitiveType.Cube : PrimitiveType.Sphere);
            obj.hideFlags = HideFlags.HideAndDontSave;
            preview.AddSingleGO(obj);
            float d = p.size_mm / 1000f;
            obj.transform.position = Vector3.zero;
            obj.transform.localScale = Vector3.one * d;
            Color color;
            if (!ColorUtility.TryParseHtmlString("#"+p.color,out color)) throw new InvalidDataException();
            var props = new MaterialPropertyBlock();
            props.SetColor("_BaseColor",color);
            props.SetColor("_Color",color);
            obj.GetComponent<Renderer>().SetPropertyBlock(props);
            var cam = preview.camera;
            cam.transform.position = new Vector3(2.5f,2.6f,-4f)*d;
            cam.transform.LookAt(Vector3.zero);
            cam.orthographic = true;
            cam.orthographicSize = d * 1.06f;
            cam.nearClipPlane = d * 0.01f;
            cam.farClipPlane = d * 15;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(.13f,.17f,.2f,1f);
            preview.lights[0].intensity = 1.2f;
            preview.lights[0].transform.rotation = Quaternion.Euler(40,-30,0);
            preview.lights[1].intensity = .6f;
            preview.lights[1].transform.rotation = Quaternion.Euler(10,140,0);
            preview.BeginStaticPreview(new Rect(0,0,448,448));
            preview.Render(true);
            image = preview.EndStaticPreview();
            if (!image) throw new InvalidOperationException("Preview failed on this pipeline.");
            captured = image.EncodeToPNG();
            if (captured == null || captured.Length < 64 || captured.Length > 4194304) throw new InvalidDataException("Invalid PNG.");
        }
        finally
        {
            if (image) UnityEngine.Object.DestroyImmediate(image);
            if (obj) UnityEngine.Object.DestroyImmediate(obj);
            preview.Cleanup();
        }
        if (Digest(File.ReadAllBytes(file)) != pin) throw new IOException("Plan changed.");
        string json = "{\"engine\":\"unity\",\"job\":\"" + p.job + "\",\"shape\":\"" + p.shape + "\",\"size_mm\":" + size +
                      ",\"plan_sha256\":\"" + pin + "\",\"png_sha256\":\"" + Digest(captured) + "\"}";
        NewFile(output,captured);
        NewFile(receipt,Encoding.UTF8.GetBytes(json));
        EditorUtility.DisplayDialog("Captured locally","Open REVIEW.cmd to check the image before sharing.","OK");
    }
}
#endif
