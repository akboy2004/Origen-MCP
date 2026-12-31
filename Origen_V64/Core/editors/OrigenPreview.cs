#if UNITY_EDITOR
using System;
using System.IO;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class OrigenPreview
{
    [Serializable] private class Plan { public string engine, shape, color; public int size_mm; }

    [MenuItem("Tools/Origen/Review V52 preview")]
    static void Import()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode || EditorApplication.isCompiling)
            throw new InvalidOperationException("Use an idle test editor.");
        string file = EditorUtility.OpenFilePanel("Review an exported Origen plan", "", "json");
        if (String.IsNullOrEmpty(file)) return;
        var info = new FileInfo(file);
        if (info.Length > 512 || (info.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException("Expected small local plan");
        byte[] bytes = File.ReadAllBytes(file);
        string raw = System.Text.Encoding.UTF8.GetString(bytes);
        var p = JsonUtility.FromJson<Plan>(raw);
        if (p == null || p.engine != "unity" || (p.shape != "cube" && p.shape != "sphere") ||
            !Regex.IsMatch(p.color ?? "", @"\A[0-9a-f]{6}\z") || p.size_mm < 50 || p.size_mm > 5000 ||
            raw != "{\"color\":\"" + p.color + "\",\"engine\":\"unity\",\"shape\":\"" + p.shape +
            "\",\"size_mm\":" + p.size_mm.ToString(System.Globalization.CultureInfo.InvariantCulture) + "}")
            throw new InvalidDataException("Invalid Unity preview plan");
        string pin;
        using (var h = SHA256.Create()) pin = BitConverter.ToString(h.ComputeHash(bytes)).Replace("-","").ToLowerInvariant();
        if (!EditorUtility.DisplayDialog("Compare this digest with the approved plan",
            $"{p.shape}  {p.size_mm} mm  #{p.color}\n{pin}\nCreate a new unsaved scene in this test project?",
            "Create preview", "Cancel")) return;
        Scene previous = SceneManager.GetActiveScene();
        Scene preview = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
        try {
            if (!SceneManager.SetActiveScene(preview)) throw new InvalidOperationException("No preview scene");
            var obj = GameObject.CreatePrimitive(p.shape=="cube" ? PrimitiveType.Cube : PrimitiveType.Sphere);
            obj.name = "Origen Preview " + pin.Substring(0,8);
            obj.transform.localScale = Vector3.one * p.size_mm / 1000f;
            var properties = new MaterialPropertyBlock();
            if (!ColorUtility.TryParseHtmlString("#"+p.color, out Color color)) throw new InvalidDataException();
            properties.SetColor("_BaseColor",color);
            properties.SetColor("_Color",color);
            obj.GetComponent<Renderer>().SetPropertyBlock(properties);
            Undo.RegisterCreatedObjectUndo(obj,"Create Origen preview");
            Selection.activeGameObject = obj;
            if (SceneView.lastActiveSceneView != null) SceneView.lastActiveSceneView.FrameSelected();
        } catch {
            EditorSceneManager.CloseScene(preview,true);
            throw;
        } finally {
            if (previous.IsValid() && previous.isLoaded) SceneManager.SetActiveScene(previous);
        }
    }
}
#endif
