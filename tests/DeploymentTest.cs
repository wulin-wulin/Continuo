// Compile with windows/Deployment.cs and the installer's two application resources.
// Exercise real HKCU and Shell Link APIs only below disposable, private test paths.
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Win32;

namespace Continuo
{
    internal static class DeploymentTest
    {
        static void Check(bool ok, string message)
        {
            if (!ok) throw new Exception(message);
        }

        static void Refuse(Action operation)
        {
            try { operation(); }
            catch (InvalidOperationException) { return; }
            catch (IOException) { return; }
            throw new Exception("Unexpected success");
        }

        static string Digest(string path)
        {
            using (var sha = SHA256.Create())
            using (var input = File.OpenRead(path))
                return BitConverter.ToString(sha.ComputeHash(input)).Replace("-", "");
        }

        // Read the saved .lnk through the Unicode shell interface. WScript.Shell
        // can return an ANSI or 8.3 spelling on an English Windows runner.
        [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
        class SavedLink { }

        [ComImport, Guid("000214F9-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface ILinkReader
        {
            void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path,
                int capacity, IntPtr findData, int flags);
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern int GetLongPathName(string path, StringBuilder result, int capacity);

        static string ExistingPath(string path)
        {
            Check(Path.IsPathRooted(path) && File.Exists(path), "Missing shortcut target: " + path);
            var full = new StringBuilder(32768);
            int length = GetLongPathName(path, full, full.Capacity);
            Check(length > 0 && length < full.Capacity, "Unable to expand shortcut target: " + path);
            return full.ToString();
        }

        static void CheckLink(string name, string expected)
        {
            Check(File.Exists(name), "Missing desktop shortcut");
            var link = new SavedLink();
            try {
                ((System.Runtime.InteropServices.ComTypes.IPersistFile)link).Load(name, 0);
                var buffer = new StringBuilder(32768);
                ((ILinkReader)link).GetPath(buffer, buffer.Capacity, IntPtr.Zero, 0);
                string actual = buffer.ToString();
                Check(String.Equals(ExistingPath(actual), ExistingPath(expected), StringComparison.OrdinalIgnoreCase),
                      "Unexpected shortcut target. Expected " + expected + ", got " + actual);
            } finally { Marshal.ReleaseComObject(link); }
        }

        static void Exercise(string temp, Deployment.Target target)
        {
            string root = Path.Combine(temp, "演示 & 方案（2）");
            string app = Path.Combine(root, "App"), exe = Path.Combine(app, "Continuo.exe");
            string projects = Path.Combine(root, "Projects");
            Directory.CreateDirectory(target.Desktop);
            Check(!Deployment.HandleArguments(new string[0]), "Normal app was intercepted");
            foreach (string invalid in new [] { "", @"C:\", @".\relative", @"\\server\share",
                Path.Combine(root, ".."), Path.Combine(root, "con.log"), Path.Combine(root, "trailing.") })
                Refuse(() => Deployment.Install(target, invalid, false));
            Check(!Directory.Exists(root), "Bad path created a directory");

            string workspace = Path.Combine(temp, "已有工作区");
            Directory.CreateDirectory(workspace);
            File.WriteAllText(Path.Combine(workspace, ".project-assistant.json"), "{}");
            Refuse(() => Deployment.Install(target, Path.Combine(workspace, "nested"), false));
            File.WriteAllText(target.Link, "personal shortcut");
            Refuse(() => Deployment.Install(target, root, true));
            Check(!Directory.Exists(root) && File.ReadAllText(target.Link) == "personal shortcut", "Shortcut collision");
            File.Delete(target.Link);
            Directory.CreateDirectory(app);
            File.WriteAllText(exe, "other app");
            Refuse(() => Deployment.Install(target, root, true));
            Check(File.ReadAllText(exe) == "other app", "Overwrote foreign executable");
            File.Delete(exe);

            Check(Deployment.Install(target, root, true) == exe, "Unexpected app path");
            string digest = Digest(exe);
            Check(Directory.Exists(projects), "Missing Projects directory");
            CheckLink(target.Link, exe);
            using (var key = Registry.CurrentUser.OpenSubKey(target.Key)) {
                Check(key != null && (string)key.GetValue("InstallLocation") == root &&
                    (string)key.GetValue("UninstallString") == "\"" + exe + "\" --uninstall" &&
                    (string)key.GetValue("DisplayName") == "Continuo" &&
                    String.Equals(digest, (string)key.GetValue("ContinuoAppSHA256"), StringComparison.OrdinalIgnoreCase),
                    "Invalid uninstall registration");
            }
            string project = Path.Combine(projects, "本地项目");
            Directory.CreateDirectory(project);
            string data = Path.Combine(project, "PROJECT.md"), notes = Path.Combine(app, "notes.txt");
            File.WriteAllText(data, "keep me");
            File.WriteAllText(notes, "personal file");
            File.WriteAllText(Path.Combine(root, "report.txt"), "keep");
            Refuse(() => Deployment.Install(target, Path.Combine(temp, "another-root"), true));
            Refuse(() => Deployment.Remove(target, root, "bad-hash"));
            using (File.Open(exe, FileMode.Open, FileAccess.Read, FileShare.Read)) {
                Refuse(() => Deployment.Install(target, root, true));
                Refuse(() => Deployment.Remove(target, root, digest));
            }

            File.WriteAllText(exe, "modified");
            Refuse(() => Deployment.Install(target, root, true));
            Refuse(() => Deployment.Remove(target, root, digest));
            Check(File.ReadAllText(exe) == "modified", "Overwrote a changed program");
            // Simulate a properly recorded earlier release before replacing it.
            using (var key = Registry.CurrentUser.OpenSubKey(target.Key, true))
                key.SetValue("ContinuoAppSHA256", Digest(exe));
            Check(Deployment.Install(target, root, true) == exe && Digest(exe) == digest,
                "In-place upgrade failed");
            Check(Directory.GetFiles(app, "*.old").Length == 0, "Upgrade left a backup");
            CheckLink(target.Link, exe);

            // A subkey prevents deletion at the last step, after both files have moved.
            using (var child = Registry.CurrentUser.CreateSubKey(target.Key + @"\block")) { }
            bool failed = false;
            try { Deployment.Remove(target, root, digest); }
            catch (InvalidOperationException) { failed = true; }
            Check(failed && File.Exists(exe) && Digest(exe) == digest, "Uninstall failed to roll back");
            CheckLink(target.Link, exe);
            Registry.CurrentUser.DeleteSubKey(target.Key + @"\block");
            Deployment.Remove(target, root, digest);
            Check(!File.Exists(exe) && !File.Exists(target.Link) && Registry.CurrentUser.OpenSubKey(target.Key) == null,
                "Uninstall did not remove owned objects");
            Check(File.ReadAllText(data) == "keep me" && File.ReadAllText(notes) == "personal file" &&
                File.ReadAllText(Path.Combine(root, "report.txt")) == "keep", "User data was modified");

            Deployment.Install(target, root, false);
            Check(!File.Exists(target.Link), "Created a shortcut without consent");
            Deployment.Install(target, root, true);
            File.WriteAllText(target.Link, "replaced");
            Deployment.Remove(target, root, digest);
            Check(File.ReadAllText(target.Link) == "replaced" && File.ReadAllText(data) == "keep me",
                "Uninstall removed user files");
            Console.WriteLine("Deployment: install, shortcut, registration, upgrade, rollback, uninstall and reinstall passed");
        }

        [STAThread]
        public static int Main()
        {
            string id = "ContinuoDeployTest-" + Guid.NewGuid().ToString("N");
            string temp = Path.GetFullPath(Path.Combine(Path.GetTempPath(), id));
            var target = new Deployment.Target(@"Software\" + id, Path.Combine(temp, "桌面"));
            try {
                Exercise(temp, target);
                return 0;
            } finally {
                Registry.CurrentUser.DeleteSubKeyTree(target.Key, false);
                if (Directory.Exists(temp) && Path.GetFileName(temp) == id &&
                    Path.GetDirectoryName(temp) == Path.GetFullPath(Path.GetTempPath()).TrimEnd('\\'))
                    Directory.Delete(temp, true);
            }
        }
    }
}
