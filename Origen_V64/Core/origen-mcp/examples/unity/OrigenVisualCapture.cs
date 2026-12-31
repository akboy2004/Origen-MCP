// Optional, manually reviewed example for a disposable Unity project.
// No automatic capture, network access, or background execution.
#if UNITY_EDITOR
using System;
using System.Collections;
using System.IO;
using UnityEngine;

public sealed class OrigenVisualCapture : MonoBehaviour
{
    private bool busy;

    [ContextMenu("Origen: Capture one Game View frame")]
    public void CaptureOneFrame()
    {
        if (!Application.isPlaying || !isActiveAndEnabled || busy)
        {
            Debug.LogWarning("Origen capture requires an active Play Mode component and no pending capture.");
            return;
        }
        string id = Guid.NewGuid().ToString("N");
        Debug.Log("Origen capture requested: " + id);
        busy = true;
        StartCoroutine(Capture(id));
    }

    private IEnumerator Capture(string id)
    {
        yield return new WaitForEndOfFrame();
        Texture2D texture = null;
        string temp = null;
        try
        {
            if (Screen.width > 4096 || Screen.height > 4096)
                throw new InvalidOperationException("Game View dimensions exceed 4096 pixels.");
            texture = ScreenCapture.CaptureScreenshotAsTexture();
            if (texture == null || texture.width > 4096 || texture.height > 4096)
                throw new InvalidOperationException("Capture unavailable or dimensions exceed limit.");
            byte[] png = ImageConversion.EncodeToPNG(texture);
            if (png == null || png.Length == 0 || png.Length > 1024 * 1024)
                throw new InvalidOperationException("PNG exceeds 1 MiB or is unavailable; choose a smaller Game View and capture again.");
            string dir = Path.Combine(Application.dataPath, "OrigenVisualFeedback");
            Directory.CreateDirectory(dir);
            if ((File.GetAttributes(dir) & FileAttributes.ReparsePoint) != 0)
                throw new IOException("Linked capture directory rejected.");
            string output = Path.Combine(dir, "capture-" + id + ".png");
            temp = Path.Combine(dir, ".capture-" + id + ".tmp");
            using (var stream = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                stream.Write(png, 0, png.Length);
                stream.Flush(true);
            }
            File.Move(temp, output); // publish complete bytes; never overwrite a previous capture
            temp = null;
            Debug.Log("Origen capture published: " + id + " (" + png.Length + " bytes)");
        }
        catch (Exception e) { Debug.LogError("Origen capture failed: " + e.Message); }
        finally
        {
            if (texture != null) Destroy(texture);
            if (temp != null) { try { File.Delete(temp); } catch (IOException) { } catch (UnauthorizedAccessException) { } }
            busy = false;
        }
    }

    private void OnDisable() { StopAllCoroutines(); busy = false; }
}
#endif
