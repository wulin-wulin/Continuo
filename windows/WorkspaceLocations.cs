using System;
using System.IO;

namespace Continuo
{
    // Keep the two choices independent. Creating a project in another window
    // must never overwrite an explicit preference.
    internal sealed class WorkspaceLocations
    {
        readonly string fixedFile, lastFile;
        string last;

        public string Parent { get; private set; }
        public bool HasDefault { get; private set; }
        public bool DefaultUnavailable { get; private set; }

        public static string SettingsDirectory()
        {
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            return String.IsNullOrEmpty(local) ? null : Path.Combine(local, "Continuo", "Setup");
        }

        public WorkspaceLocations(string directory)
        {
            if (!String.IsNullOrEmpty(directory)) {
                fixedFile = Path.Combine(directory, "default-parent.txt");
                lastFile = Path.Combine(directory, "last-parent.txt");
            }
            last = Read(lastFile);
            Resolve();
        }

        static string Read(string file)
        {
            try {
                if (!File.Exists(file) || new FileInfo(file).Length > 4096) return null;
                string value = File.ReadAllText(file).Trim();
                if (Engine.LocalDrivePath(value) && Directory.Exists(value))
                    return Path.GetFullPath(value);
            } catch (IOException) { }
              catch (UnauthorizedAccessException) { }
              catch (ArgumentException) { }
              catch (NotSupportedException) { }
            return null;
        }

        void Resolve()
        {
            HasDefault = File.Exists(fixedFile);
            string pinned = Read(fixedFile);
            DefaultUnavailable = HasDefault && pinned == null;
            if (pinned != null) { Parent = pinned; return; }
            if (Directory.Exists(last)) { Parent = last; return; }
            string home = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
            if (String.IsNullOrEmpty(home)) home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            Parent = Path.Combine(home, "Continuo");
        }

        static void Save(string file, string value)
        {
            if (file == null) throw new IOException("无法访问此账户的本地设置目录。");
            string folder = Path.GetDirectoryName(file);
            Directory.CreateDirectory(folder);
            string temp = Path.Combine(folder, Path.GetRandomFileName());
            try {
                File.WriteAllText(temp, value);
                if (File.Exists(file)) File.Replace(temp, file, null);
                else File.Move(temp, file);
            } finally {
                if (File.Exists(temp)) File.Delete(temp);
            }
        }

        public void SetDefault(string folder)
        {
            if (!Engine.LocalDrivePath(folder) || !Directory.Exists(folder))
                throw new IOException("请选择本机上已有的父目录。");
            for (var dir = new DirectoryInfo(folder); dir != null; dir = dir.Parent)
                if (File.Exists(Path.Combine(dir.FullName, ".project-assistant.json")))
                    throw new IOException("不能在已有工作区内新建项目，请选择它的上级目录。");
            Save(fixedFile, Path.GetFullPath(folder));
            Resolve();
        }

        public void FollowLast()
        {
            if (HasDefault) File.Delete(fixedFile);
            last = Read(lastFile) ?? last;
            Resolve();
        }

        public void Created(string workspace)
        {
            last = Path.GetDirectoryName(workspace);
            Resolve();
            Save(lastFile, last);
        }
    }
}
