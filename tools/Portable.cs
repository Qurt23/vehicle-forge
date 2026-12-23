// Build-machine only. The Windows application never runs an SDK or a package manager.
using System;
using System.IO;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Windows.Forms;

static class VehicleForge {
    static string Hash(string path) {
        using (var file = File.OpenRead(path))
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(file)).Replace("-", "").ToLowerInvariant();
    }

    [STAThread]
    static int Main(string[] args) {
        try {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string manifest = Path.Combine(root, "files.sha256");
            if (Hash(manifest) != "MANIFEST_DIGEST")
                throw new InvalidDataException("This ZIP is incomplete or has changed.");
            foreach (string line in File.ReadAllLines(manifest)) {
                string name = line.Substring(66);
                if (Hash(Path.Combine(root, name)) != line.Substring(0, 64))
                    throw new InvalidDataException("Missing or changed file: " + name);
            }
            string script = Path.Combine(root, @"app\studio\portable_main.py");
            var start = new ProcessStartInfo(Path.Combine(root, @"runtime\pythonw.exe"),
                "-I -B -X utf8 \"" + script + "\"");
            start.WorkingDirectory = Path.Combine(root, "app");
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            foreach (string variable in new [] { "PYTHONPATH", "PYTHONHOME", "QT_PLUGIN_PATH",
                    "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH", "QT_QPA_PLATFORM" })
                start.EnvironmentVariables.Remove(variable);
            using (var child = Process.Start(start)) {
                child.WaitForExit();
                return child.ExitCode;
            }
        } catch (Exception ex) {
            MessageBox.Show(ex.Message + "\nExtract the complete ZIP into a new folder and try again.",
                "Vehicle Forge", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
