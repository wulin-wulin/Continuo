// Per-user installation. Shared by the outer installer and the installed application.
// Projects (including their own runtimes) never participate in program replacement.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows;
using Microsoft.Win32;

namespace Continuo
{
    internal static class Deployment
    {
        const string UninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\Continuo";
        const string Filename = "Continuo.exe";
        static readonly Assembly Program = typeof(Deployment).Assembly;

        // Explicit redirection for the isolated test harness. There are no CLI or
        // environment variable overrides for the actual uninstall key or desktop.
        internal sealed class Target
        {
            internal readonly string Key, Desktop;
            internal Target(string key, string desktop) { Key = key; Desktop = desktop; }
            internal string Link { get { return Path.Combine(Desktop, "Continuo.lnk"); } }
        }

        static Target Current()
        {
            return new Target(UninstallKey, Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
        }

        static bool Same(string a, string b)
        {
            return String.Equals(a, b, StringComparison.OrdinalIgnoreCase);
        }

        static void Require(bool yes, string message)
        {
            if (!yes) throw new InvalidOperationException(message);
        }

        static string Executable(string root) { return Path.Combine(root, "App", Filename); }

        sealed class Registration
        {
            internal string Root, Version, Digest, LinkDigest;

            internal static Registration Read(string name)
            {
                using (var key = Registry.CurrentUser.OpenSubKey(name)) {
                    if (key == null) return null;
                    var info = new Registration {
                        Root = key.GetValue("InstallLocation") as string,
                        Version = key.GetValue("DisplayVersion") as string,
                        Digest = key.GetValue("ContinuoAppSHA256") as string,
                        LinkDigest = key.GetValue("ContinuoLinkSHA256", "") as string
                    };
                    Require(key.GetValue("DisplayName") as string == "Continuo" &&
                        !String.IsNullOrEmpty(info.Root) && !String.IsNullOrEmpty(info.Version) &&
                        Regex.IsMatch(info.Digest ?? "", @"\A[0-9A-Fa-f]{64}\z") &&
                        key.GetValue("UninstallString") as string == Command(info.Root),
                        "已有的卸载信息无法识别。已停止操作，以保留原有程序。");
                    return info;
                }
            }

            static string Command(string root) { return "\"" + Executable(root) + "\" --uninstall"; }

            internal void Write(string name)
            {
                using (var key = Registry.CurrentUser.CreateSubKey(name)) {
                    key.SetValue("DisplayName", "Continuo");
                    key.SetValue("DisplayVersion", Version);
                    key.SetValue("InstallLocation", Root);
                    key.SetValue("DisplayIcon", "\"" + Executable(Root) + "\",0");
                    key.SetValue("UninstallString", Command(Root));
                    key.SetValue("NoModify", 1);
                    key.SetValue("NoRepair", 1);
                    key.SetValue("ContinuoAppSHA256", Digest);
                    key.SetValue("ContinuoLinkSHA256", LinkDigest ?? "");
                }
            }
        }

        public static string InstalledRoot
        {
            get {
                var old = Registration.Read(UninstallKey);
                return old == null ? null : old.Root;
            }
        }

        public static string DefaultRoot
        {
            get {
                string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                return InstalledRoot ?? Path.Combine(local, "Programs", "Continuo");
            }
        }

        // Reject links even if they are dangling. File.Exists/Directory.Exists alone
        // would also mistake access errors for an unused destination.
        static bool Exists(string path, bool directory)
        {
            FileAttributes flags;
            try { flags = File.GetAttributes(path); }
            catch (FileNotFoundException) { return false; }
            catch (DirectoryNotFoundException) { return false; }
            Require((flags & FileAttributes.ReparsePoint) == 0, "请选择本机目录，不能使用链接或重定向路径。");
            Require(((flags & FileAttributes.Directory) != 0) == directory,
                "安装位置与已有文件或目录冲突，请选择其他目录。");
            return true;
        }

        static string ValidateRoot(string value)
        {
            Require(!String.IsNullOrWhiteSpace(value) && Regex.IsMatch(value, @"^[A-Za-z]:[\\/]"),
                "请选择本机上的完整安装目录。");
            string path = value.Replace('/', '\\').TrimEnd('\\');
            Require(path.Length > 3 && path.Length <= 200, "请在磁盘内选择一个路径较短的专用文件夹。");
            foreach (string part in path.Substring(3).Split('\\'))
                Require(part.Length > 0 && part.IndexOfAny(Path.GetInvalidFileNameChars()) < 0 &&
                    !part.EndsWith(".") && !part.EndsWith(" ") &&
                    !Regex.IsMatch(part, @"^(con|nul|prn|aux|com\d|lpt\d)(\.|$)", RegexOptions.IgnoreCase),
                    "安装目录包含无效名称。");
            path = Path.GetFullPath(path);
            DriveType disk = new DriveInfo(Path.GetPathRoot(path)).DriveType;
            Require(disk == DriveType.Fixed || disk == DriveType.Removable, "请选择本机磁盘。");
            string windows = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
            Require(!Same(path, windows) && !path.StartsWith(windows + "\\", StringComparison.OrdinalIgnoreCase),
                "不能安装在 Windows 系统目录内。");
            foreach (var folder in new [] { Environment.SpecialFolder.UserProfile, Environment.SpecialFolder.DesktopDirectory,
                Environment.SpecialFolder.MyDocuments, Environment.SpecialFolder.ApplicationData,
                Environment.SpecialFolder.LocalApplicationData, Environment.SpecialFolder.ProgramFiles,
                Environment.SpecialFolder.ProgramFilesX86, Environment.SpecialFolder.CommonApplicationData })
                Require(!Same(path, Environment.GetFolderPath(folder)), "请为 Continuo 选择单独的子目录。");
            for (var dir = new DirectoryInfo(path); dir != null; dir = dir.Parent) {
                if (Exists(dir.FullName, true))
                    Require(!File.Exists(Path.Combine(dir.FullName, ".project-assistant.json")),
                        "不能把软件安装在已有工作区内，请另选目录。");
            }
            return path;
        }

        static string Digest(Stream stream)
        {
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "");
        }

        static string Digest(string path)
        {
            using (var stream = File.OpenRead(path)) return Digest(stream);
        }

        static void CheckProgram(string exe, Registration old)
        {
            Require(old != null, "此处已有同名程序，未覆盖。请更换安装目录。");
            try {
                using (var file = File.Open(exe, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
                    Require(Same(old.Digest, Digest(file)), "已安装的程序文件有变化。为保留它，已停止操作。");
            } catch (IOException) {
                throw new IOException("无法独占程序文件。请先关闭其他 Continuo 窗口，再重试。");
            }
        }

        static Registration Extract(string root, string stage)
        {
            var version = Program.GetCustomAttribute<AssemblyInformationalVersionAttribute>();
            var info = new Registration {
                Root = root,
                Version = version == null ? Program.GetName().Version.ToString(3) : version.InformationalVersion
            };
            using (var app = Program.GetManifestResourceStream(Filename))
            using (var hash = Program.GetManifestResourceStream("Continuo.sha256")) {
                Require(app != null && hash != null, "安装资源缺失，请重新获取安装包。");
                using (var reader = new StreamReader(hash)) info.Digest = reader.ReadToEnd().Trim();
                using (var output = new FileStream(stage, FileMode.CreateNew, FileAccess.Write)) app.CopyTo(output);
            }
            Require(Same(info.Digest, Digest(stage)), "程序校验失败，请重新获取完整安装包。");
            return info;
        }

        // Shell links use the built-in Shell Link COM object, without WSH or a shell command.
        [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
        class ShellLink { }

        [ComImport, Guid("000214F9-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IShellLinkW
        {
            void GetPath(); void GetIDList(); void SetIDList(); void GetDescription();
            void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string value);
            void GetWorkingDirectory();
            void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string value);
            void GetArguments(); void SetArguments(); void GetHotkey(); void SetHotkey();
            void GetShowCmd(); void SetShowCmd(); void GetIconLocation(); void SetIconLocation();
            void SetRelativePath(); void Resolve();
            void SetPath([MarshalAs(UnmanagedType.LPWStr)] string path);
        }

        static void MakeLink(string path, string exe)
        {
            var obj = new ShellLink();
            try {
                var link = (IShellLinkW)obj;
                link.SetPath(exe);
                link.SetWorkingDirectory(Path.GetDirectoryName(exe));
                link.SetDescription("Continuo");
                ((System.Runtime.InteropServices.ComTypes.IPersistFile)obj).Save(path, true);
            } finally { Marshal.ReleaseComObject(obj); }
        }

        static bool OwnLink(Target target, Registration info)
        {
            if (info == null || String.IsNullOrEmpty(info.LinkDigest) || String.IsNullOrEmpty(target.Desktop))
                return false;
            try {
                var file = new FileInfo(target.Link);
                return file.Exists && (file.Attributes & FileAttributes.ReparsePoint) == 0 &&
                    file.Length < 1024 * 1024 && Same(Digest(target.Link), info.LinkDigest);
            } catch (IOException) { return false; }
              catch (UnauthorizedAccessException) { return false; }
        }

        static void TryDelete(string path, bool folder)
        {
            try {
                if (folder) Directory.Delete(path, false);
                else File.Delete(path);
            } catch (IOException) { }
              catch (UnauthorizedAccessException) { }
        }

        static T Exclusive<T>(Func<T> operation)
        {
            using (var gate = new Mutex(false, @"Local\Continuo.Setup." + WindowsIdentity.GetCurrent().User.Value)) {
                try { Require(gate.WaitOne(0), "已有安装或卸载操作正在进行，请稍后再试。"); }
                catch (AbandonedMutexException) { }
                try { return operation(); }
                finally { gate.ReleaseMutex(); }
            }
        }

        public static string Install(string root, bool shortcut)
        {
            return Install(Current(), root, shortcut);
        }

        internal static string Install(Target target, string root, bool shortcut)
        {
            return Exclusive(() => InstallFiles(target, ValidateRoot(root), shortcut));
        }

        static string InstallFiles(Target target, string root, bool shortcut)
        {
            Registration old = Registration.Read(target.Key);
            Require(old == null || Same(root, old.Root), "此账户已安装 Continuo。如需换位置，请先卸载软件。项目会保留。");
            string exe = Executable(root), app = Path.GetDirectoryName(exe);
            string projects = Path.Combine(root, "Projects");
            bool newRoot = !Exists(root, true), newApp = !Exists(app, true), newProjects = !Exists(projects, true);
            Require(!File.Exists(Path.Combine(app, ".project-assistant.json")) &&
                !File.Exists(Path.Combine(projects, ".project-assistant.json")), "App 或 Projects 已是工作区，请另选安装位置。");
            bool replace = Exists(exe, false);
            if (!newApp) {
                foreach (string file in Directory.EnumerateFiles(app))
                    Require(!Same(Path.GetExtension(file), ".dll") && !Same(file, exe + ".config"),
                        "App 内存在其他程序的运行文件，请另选安装位置。");
            }
            if (replace) CheckProgram(exe, old);
            bool keepLink = OwnLink(target, old);
            if (shortcut && !keepLink) {
                Require(!String.IsNullOrEmpty(target.Desktop) && Directory.Exists(target.Desktop),
                    "无法访问桌面，请取消创建快捷方式后重试。");
                Require(!Exists(target.Link, false), "桌面已有其他同名文件。请取消创建快捷方式，或先将该文件改名。");
            }
            string id = Guid.NewGuid().ToString("N");
            string stage = Path.Combine(app, id + ".tmp"), backup = Path.Combine(app, id + ".old");
            string stagedLink = Path.Combine(target.Desktop, id + ".lnk");
            bool published = false, createdLink = false, committed = false;
            try {
                Directory.CreateDirectory(app);
                Directory.CreateDirectory(projects);
                if (!newProjects && old == null) {
                    using (new FileStream(Path.Combine(projects, id + ".tmp"), FileMode.CreateNew,
                        FileAccess.Write, FileShare.None, 4096, FileOptions.DeleteOnClose)) { }
                }
                Registration next = Extract(root, stage);
                if (replace) File.Replace(stage, exe, backup);
                else File.Move(stage, exe);
                published = true;
                if (keepLink) next.LinkDigest = old.LinkDigest;
                else if (shortcut) {
                    MakeLink(stagedLink, exe);
                    next.LinkDigest = Digest(stagedLink);
                    File.Move(stagedLink, target.Link);
                    createdLink = true;
                }
                try { next.Write(target.Key); }
                catch {
                    if (old != null) old.Write(target.Key);
                    else Registry.CurrentUser.DeleteSubKey(target.Key, false);
                    throw;
                }
                committed = true;
                if (replace) TryDelete(backup, false);
                return exe;
            } catch {
                if (createdLink) TryDelete(target.Link, false);
                if (published) {
                    if (replace) File.Replace(backup, exe, null);
                    else File.Delete(exe);
                }
                throw;
            } finally {
                TryDelete(stage, false);
                if (shortcut && !keepLink) TryDelete(stagedLink, false);
                if (!committed) {
                    if (newProjects) TryDelete(projects, true);
                    if (newApp) TryDelete(app, true);
                    if (newRoot) TryDelete(root, true);
                }
            }
        }

        // Only the exact registered binary and unchanged desktop link may be removed.
        // Retain the root, Projects, any unrelated files and all local user settings.
        internal static void Remove(Target target, string confirmedRoot, string digest)
        {
            Exclusive(() => {
                Registration info = Registration.Read(target.Key);
                Require(info != null && Same(info.Root, confirmedRoot) && Same(info.Digest, digest),
                    "安装信息已变化，请在 Windows 设置中重新发起卸载。");
                string exe = Executable(ValidateRoot(info.Root)), app = Path.GetDirectoryName(exe);
                Require(Exists(app, true) && Exists(exe, false), "找不到已安装的程序。");
                CheckProgram(exe, info);
                bool link = OwnLink(target, info);
                string id = Guid.NewGuid().ToString("N") + ".tmp";
                string backup = Path.Combine(app, id), oldLink = Path.Combine(target.Desktop, id);
                File.Move(exe, backup);
                try {
                    if (link) File.Move(target.Link, oldLink);
                    try { Registry.CurrentUser.DeleteSubKey(target.Key); }
                    catch {
                        if (link) File.Move(oldLink, target.Link);
                        throw;
                    }
                } catch {
                    File.Move(backup, exe);
                    throw;
                }
                if (link) TryDelete(oldLink, false);
                TryDelete(backup, false);
                TryDelete(app, true);
                return true;
            });
        }

        static void StartUninstaller(string exe, string digest)
        {
            string dir = Path.Combine(Path.GetTempPath(), "Continuo-Uninstall-" + Guid.NewGuid().ToString("N"));
            var acl = new DirectorySecurity();
            acl.SetAccessRuleProtection(true, false);
            acl.AddAccessRule(new FileSystemAccessRule(WindowsIdentity.GetCurrent().User, FileSystemRights.FullControl,
                InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit, PropagationFlags.None, AccessControlType.Allow));
            Directory.CreateDirectory(dir, acl);
            string helper = Path.Combine(dir, Filename);
            try {
                File.Copy(exe, helper);
                File.SetAttributes(helper, FileAttributes.Temporary);
                Require(Same(Digest(helper), digest), "卸载程序校验失败，已停止。");
                using (var process = Process.Start(new ProcessStartInfo(helper, "--confirm-uninstall") {
                    UseShellExecute = false, WorkingDirectory = dir
                })) Require(process != null, "无法启动卸载程序。");
            } catch {
                TryDelete(helper, false);
                TryDelete(dir, true);
                throw;
            }
        }

        public static bool HandleArguments(string[] args)
        {
            if (args == null || args.Length != 1 ||
                (args[0] != "--uninstall" && args[0] != "--confirm-uninstall")) return false;
            var target = Current();
            Registration info = Registration.Read(target.Key);
            Require(info != null && Same(Digest(Program.Location), info.Digest), "未找到与此版本匹配的安装信息。");
            string exe = Executable(ValidateRoot(info.Root));
            if (args[0] == "--uninstall") {
                Require(Same(Program.Location, exe), "请从 Windows 的“已安装的应用”中卸载 Continuo。");
                StartUninstaller(exe, info.Digest);
            } else {
                Require(!Same(Program.Location, exe), "请从 Windows 的“已安装的应用”中卸载 Continuo。");
                if (MessageBox.Show("卸载 Continuo？\n\n" + exe +
                    "\n\n将移除程序和它创建的桌面快捷方式。所有项目、记录和个人文件都会保留。",
                    "卸载 Continuo", MessageBoxButton.YesNo, MessageBoxImage.Question,
                    MessageBoxResult.No) == MessageBoxResult.Yes) {
                    Remove(target, info.Root, info.Digest);
                    MessageBox.Show("Continuo 已卸载。项目和个人文件已保留。", "Continuo");
                }
            }
            return true;
        }
    }
}
