using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace Continuo
{
    internal sealed class ProjectEntry
    {
        public string Folder { get; private set; }
        public string Name { get; private set; }
        public string Next { get; private set; }
        public DateTime LastOpened { get; private set; }
        public bool Available { get; private set; }

        internal ProjectEntry(string folder, DateTime opened)
        {
            Folder = folder;
            Name = Path.GetFileName(folder);
            Next = "";
            LastOpened = opened;
        }

        // Never execute code from a registered workspace or read its chat archive.
        static bool OrdinaryFile(string file)
        {
            return File.Exists(file) && (File.GetAttributes(file) & FileAttributes.ReparsePoint) == 0;
        }

        static string SmallFile(string path)
        {
            if (!OrdinaryFile(path)) return null;
            using (var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
            using (var reader = new StreamReader(stream, Encoding.UTF8))
                return stream.Length > 65536 ? null : reader.ReadToEnd();
        }

        static bool IsWorkspace(string folder)
        {
            for (var dir = new DirectoryInfo(folder); dir != null; dir = dir.Parent)
                if (!dir.Exists || (dir.Attributes & FileAttributes.ReparsePoint) != 0) return false;
            if (!OrdinaryFile(Path.Combine(folder, "PROJECT.md"))) return false;
            string marker = SmallFile(Path.Combine(folder, ".project-assistant.json"));
            if (String.IsNullOrWhiteSpace(marker)) return false;
            var json = new JavaScriptSerializer { RecursionLimit = 8 };
            var meta = json.DeserializeObject(marker) as Dictionary<string, object>;
            object product, managed, capture;
            return meta != null && meta.TryGetValue("product", out product) && "project-assistant".Equals(product)
                && meta.TryGetValue("managed", out managed) && managed is Dictionary<string, object>
                && meta.TryGetValue("auto_memory", out capture) && capture is bool;
        }

        // PROJECT.md is user-editable and can grow. Only the title is relevant.
        static string ReadTitle(string file)
        {
            using (var input = new StreamReader(file, Encoding.UTF8)) {
                if (input.Read() != '#' || input.Read() != ' ') return "";
                var title = new StringBuilder();
                for (int i = 0; i < 160; i++) {
                    int ch = input.Read();
                    if (ch < 0 || ch == '\r' || ch == '\n') break;
                    title.Append((char)ch);
                }
                if (title.Length != 0 && Char.IsHighSurrogate(title[title.Length - 1])) title.Length--;
                return title.ToString().Trim();
            }
        }

        static string SingleStep(string text)
        {
            if (text == null || !text.StartsWith("# 当前工作台", StringComparison.Ordinal)) return "";
            int headings = 0;
            string step = null;
            using (var reader = new StringReader(text)) {
                string line;
                while ((line = reader.ReadLine()) != null) {
                    if (line.StartsWith("## ", StringComparison.Ordinal) && ++headings > 1) return "";
                    if (!line.StartsWith("下一步　", StringComparison.Ordinal)) continue;
                    if (step != null || headings != 1) return "";
                    step = line.Substring(4).Trim();
                }
            }
            if (String.IsNullOrEmpty(step)) return "";
            // Reverse desk.py's Markdown escaping only for display in plain text.
            step = WebUtility.HtmlDecode(Regex.Replace(step, @"\\([\\\[\]!*_\x60])", "$1"));
            return step.Length <= 60 ? step : step.Substring(0, Char.IsHighSurrogate(step[59]) ? 59 : 60) + "…";
        }

        internal void Inspect()
        {
            try {
                if (!IsWorkspace(Folder)) return;
                Available = true;
                string title = ReadTitle(Path.Combine(Folder, "PROJECT.md"));
                if (title.Length != 0) Name = title;
                Next = SingleStep(SmallFile(Path.Combine(Folder, "NOW.md")));
            } catch (IOException) { }
              catch (UnauthorizedAccessException) { }
              catch (ArgumentException) { }
              catch (InvalidOperationException) { }
              catch (FormatException) { }
              catch (OverflowException) { }
        }
    }

    // Persist paths and UTC timestamps only. Metadata is read afresh, never copied
    // to settings. A disconnected drive preserves its place in the list.
    internal sealed class Projects
    {
        readonly string index;
        const int Limit = 1024 * 1024;

        public Projects(string settingsDirectory)
        {
            if (!String.IsNullOrEmpty(settingsDirectory))
                index = Path.Combine(settingsDirectory, "recent-projects.txt");
        }

        static string Normalize(string path)
        {
            if (!Engine.LocalDrivePath(path) || path.IndexOf(':', 2) >= 0 ||
                path.IndexOfAny(Path.GetInvalidPathChars()) >= 0) return null;
            try {
                string folder = Path.GetFullPath(path).TrimEnd('\\');
                return folder.Length < 4 ? null : folder;
            } catch (ArgumentException) { }
              catch (IOException) { }
              catch (NotSupportedException) { }
            return null;
        }

        List<ProjectEntry> ReadIndex()
        {
            var list = new List<ProjectEntry>();
            if (!File.Exists(index)) return list;
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            using (var file = new FileStream(index, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
            using (var reader = new StreamReader(file, Encoding.UTF8)) {
                if (file.Length > Limit) throw new IOException("最近项目列表过大，请核对本机设置。");
                string line;
                while ((line = reader.ReadLine()) != null) {
                    int split = line.IndexOf('\t');
                    long ticks;
                    if (split < 1 || !Int64.TryParse(line.Substring(0, split), NumberStyles.None,
                        CultureInfo.InvariantCulture, out ticks) || ticks > DateTime.MaxValue.Ticks) continue;
                    string folder = Normalize(line.Substring(split + 1));
                    if (folder == null || !seen.Add(folder)) continue;
                    list.Add(new ProjectEntry(folder, new DateTime(ticks, DateTimeKind.Utc).ToLocalTime()));
                }
            }
            return list;
        }

        public List<ProjectEntry> Load()
        {
            var list = ReadIndex();
            foreach (var item in list) item.Inspect();
            return list;
        }

        public void Remember(string path)
        {
            string folder = Normalize(path);
            if (folder == null) throw new IOException("请选择本机磁盘上的工作区目录。");
            var item = new ProjectEntry(folder, DateTime.Now);
            item.Inspect();
            if (!item.Available) throw new IOException("请选中有效的 Continuo 工作区，目录内应有 PROJECT.md 和工作区标识。");
            Change(folder, item);
        }

        public void Forget(string path)
        {
            string folder = Normalize(path);
            if (folder != null) Change(folder, null);
        }

        void Change(string folder, ProjectEntry item)
        {
            if (index == null) throw new IOException("无法访问此账户的本地设置目录。");
            string directory = Path.GetDirectoryName(index);
            Directory.CreateDirectory(directory);
            // Serialize the read/modify/replace sequence between desktop windows.
            using (new FileStream(index + ".lock", FileMode.OpenOrCreate, FileAccess.Write, FileShare.None)) {
                var list = ReadIndex();
                list.RemoveAll(p => String.Equals(p.Folder, folder, StringComparison.OrdinalIgnoreCase));
                if (item != null) list.Insert(0, item);
                string temp = Path.Combine(directory, Path.GetRandomFileName());
                try {
                    using (var output = new StreamWriter(temp)) {
                        foreach (var entry in list)
                            output.WriteLine(entry.LastOpened.ToUniversalTime().Ticks.ToString(CultureInfo.InvariantCulture)
                                + "\t" + entry.Folder);
                    }
                    if (new FileInfo(temp).Length > Limit) throw new IOException("最近项目列表已满，请先移除不再使用的项目。");
                    if (File.Exists(index)) File.Replace(temp, index, null);
                    else File.Move(temp, index);
                } finally { if (File.Exists(temp)) File.Delete(temp); }
            }
        }
    }
}
