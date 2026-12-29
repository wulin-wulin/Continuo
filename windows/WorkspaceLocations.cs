using System;
using System.IO;

namespace Continuo
{
    // Keep the pinned directory, policy and last successful creation independent.
    // A creation in another window must never overwrite an explicit preference.
    internal sealed class WorkspaceLocations
    {
        readonly string fixedFile, lastFile, policyFile;
        readonly string projectsRoot, installRoot, appDirectory;
        string last;

        public string Parent { get; private set; }
        public string Policy { get; private set; }
        public bool HasDefault { get; private set; }
        public bool DefaultUnavailable { get; private set; }

        public static string SettingsDirectory()
        {
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            return String.IsNullOrEmpty(local) ? null : Path.Combine(local, "Continuo", "Setup");
        }

        public WorkspaceLocations(string directory) : this(directory, null) { }

        public WorkspaceLocations(string directory, string projectsRoot)
        {
            if (!String.IsNullOrEmpty(directory)) {
                fixedFile = Path.Combine(directory, "default-parent.txt");
                lastFile = Path.Combine(directory, "last-parent.txt");
                policyFile = Path.Combine(directory, "location-policy.txt");
            }
            if (!String.IsNullOrEmpty(projectsRoot)) {
                this.projectsRoot = Path.GetFullPath(projectsRoot).TrimEnd('\\');
                installRoot = Path.GetDirectoryName(this.projectsRoot);
                appDirectory = Path.Combine(installRoot, "App");
            }
            last = ReadFolder(lastFile);
            Resolve();
        }

        static string ReadSetting(string file)
        {
            try {
                if (!File.Exists(file) || new FileInfo(file).Length > 4096) return null;
                return File.ReadAllText(file).Trim();
            } catch (IOException) { }
              catch (UnauthorizedAccessException) { }
              catch (ArgumentException) { }
              catch (NotSupportedException) { }
            return null;
        }

        bool InApp(string path)
        {
            return appDirectory != null && (String.Equals(path, appDirectory, StringComparison.OrdinalIgnoreCase) ||
                   path.StartsWith(appDirectory + "\\", StringComparison.OrdinalIgnoreCase));
        }

        public void CheckTarget(string path)
        {
            string target = Path.GetFullPath(path).TrimEnd('\\');
            if (InApp(target) || String.Equals(target, installRoot, StringComparison.OrdinalIgnoreCase) ||
                String.Equals(target, projectsRoot, StringComparison.OrdinalIgnoreCase))
                throw new IOException("请为项目选择独立目录，避开程序文件夹和项目父目录。");
        }

        string ReadFolder(string file)
        {
            string value = ReadSetting(file);
            if (!Engine.LocalDrivePath(value) || !Directory.Exists(value)) return null;
            string path = Path.GetFullPath(value);
            return InApp(path.TrimEnd('\\')) ? null : path;
        }

        void Resolve()
        {
            HasDefault = File.Exists(fixedFile);
            string pinned = ReadFolder(fixedFile);
            DefaultUnavailable = HasDefault && pinned == null;
            string choice = ReadSetting(policyFile);
            bool follow = choice == "last" ||
                (choice != "default" && (projectsRoot == null || last != null));
            Policy = HasDefault ? "fixed" : follow ? "last" : "default";
            if (pinned != null) { Parent = pinned; return; }
            if (Policy != "default" && Directory.Exists(last)) { Parent = last; return; }
            if (projectsRoot != null) { Parent = projectsRoot; return; }
            string home = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
            if (String.IsNullOrEmpty(home)) home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            Parent = Path.Combine(home, "Continuo");
        }

        static void Save(string file, string value, bool onlyIfMissing = false)
        {
            if (file == null) throw new IOException("无法访问此账户的本地设置目录。");
            string folder = Path.GetDirectoryName(file);
            Directory.CreateDirectory(folder);
            string temp = Path.Combine(folder, Path.GetRandomFileName());
            try {
                File.WriteAllText(temp, value);
                if (File.Exists(file)) {
                    if (!onlyIfMissing) File.Replace(temp, file, null);
                }
                else File.Move(temp, file);
            } finally {
                if (File.Exists(temp)) File.Delete(temp);
            }
        }

        public void SetDefault(string folder)
        {
            if (!Engine.LocalDrivePath(folder) || !Directory.Exists(folder))
                throw new IOException("请选择本机上已有的父目录。");
            if (InApp(Path.GetFullPath(folder).TrimEnd('\\')))
                throw new IOException("请在程序文件夹 App 之外存放项目。");
            for (var dir = new DirectoryInfo(folder); dir != null; dir = dir.Parent)
                if (File.Exists(Path.Combine(dir.FullName, ".project-assistant.json")))
                    throw new IOException("不能在已有工作区内新建项目，请选择它的上级目录。");
            Save(fixedFile, Path.GetFullPath(folder));
            Resolve();
        }

        public void FollowLast() { ChoosePolicy("last"); }
        public void UseDefault() { ChoosePolicy("default"); }

        void ChoosePolicy(string value)
        {
            Save(policyFile, value);
            if (HasDefault) File.Delete(fixedFile);
            last = ReadFolder(lastFile) ?? last;
            Resolve();
        }

        public void Created(string workspace)
        {
            // Without this distinction a fresh install's first one-off directory
            // would look like an inherited pre-install "follow last" preference.
            if (Policy == "default") Save(policyFile, "default", true);
            last = Path.GetDirectoryName(workspace);
            Resolve();
            Save(lastFile, last);
        }
    }
}
