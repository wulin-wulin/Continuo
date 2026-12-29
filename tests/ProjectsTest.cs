using System;
using System.IO;
using Continuo;

static class ProjectsTest
{
    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Reject(Action action)
    {
        try { action(); }
        catch (IOException) { return; }
        throw new Exception("An invalid path was accepted.");
    }

    static string MakeProject(string parent, string name)
    {
        string directory = Directory.CreateDirectory(Path.Combine(parent, name)).FullName;
        File.WriteAllText(Path.Combine(directory, ".project-assistant.json"),
            "{\"product\":\"project-assistant\",\"managed\":{},\"auto_memory\":false}");
        File.WriteAllText(Path.Combine(directory, "PROJECT.md"), "# 示例标题\n\n正文");
        return directory;
    }

    static void Exercise(string root)
    {
        string settings = Path.Combine(root, "settings");
        string app = Directory.CreateDirectory(Path.Combine(root, "App")).FullName;
        string projects = Directory.CreateDirectory(Path.Combine(root, "Projects")).FullName;
        string ext = Directory.CreateDirectory(Path.Combine(root, "external")).FullName;
        string a = MakeProject(projects, "甲");
        string b = MakeProject(ext, "乙 & 其他");
        var loc = new WorkspaceLocations(settings, projects);
        Check(loc.Policy == "default" && loc.Parent == projects && !Directory.Exists(settings), "First launch");
        Reject(() => loc.CheckTarget(app));
        Reject(() => loc.CheckTarget(projects));
        Reject(() => loc.CheckTarget(Path.Combine(app, "unsafe")));
        Reject(() => loc.CheckTarget(root));
        Reject(() => loc.SetDefault(app));
        Reject(() => loc.SetDefault(b));
        loc.CheckTarget(Path.Combine(root, "Apples", "ok"));
        loc.Created(b);
        loc = new WorkspaceLocations(settings, projects);
        Check(loc.Parent == projects && loc.Policy == "default", "One-off custom path leaked into defaults");
        loc.FollowLast();
        Check(loc.Parent == ext && loc.Policy == "last", "Restore latest actual creation");
        loc.SetDefault(ext);
        loc.Created(a);
        loc = new WorkspaceLocations(settings, projects);
        Check(loc.HasDefault && loc.Policy == "fixed" && loc.Parent == ext, "Fixed parent");
        loc.FollowLast();
        Check(!loc.HasDefault && loc.Parent == projects, "Follow last after pin");
        loc.Created(b);
        loc.UseDefault();
        Check(new WorkspaceLocations(settings, projects).Parent == projects, "Switch back to install directory");
        string legacy = Directory.CreateDirectory(Path.Combine(root, "old")).FullName;
        File.WriteAllText(Path.Combine(legacy, "last-parent.txt"), ext);
        loc = new WorkspaceLocations(legacy, projects);
        Check(loc.Policy == "last" && loc.Parent == ext, "Legacy last parent");
        File.WriteAllText(Path.Combine(legacy, "default-parent.txt"), projects);
        Check(new WorkspaceLocations(legacy, projects).Parent == projects, "Legacy pin");
        File.WriteAllText(Path.Combine(legacy, "default-parent.txt"), Path.Combine(root, "missing"));
        loc = new WorkspaceLocations(legacy, projects);
        Check(loc.DefaultUnavailable && loc.Parent == ext, "Unavailable legacy pin");
        File.WriteAllText(Path.Combine(legacy, "last-parent.txt"), app);
        Check(new WorkspaceLocations(legacy, projects).Parent == projects, "Unsafe legacy preferred directory");

        var catalog = new Projects(settings);
        Check(catalog.Load().Count == 0, "Empty first launch");
        Reject(() => catalog.Remember(projects));
        Reject(() => catalog.Remember("relative"));
        Reject(() => catalog.Remember(@"\\example\project"));
        catalog.Remember(a);
        Check(catalog.Load()[0].Next == "", "Missing NOW.md");
        File.AppendAllText(Path.Combine(a, "PROJECT.md"), new String('x', 65536));
        string now = Path.Combine(a, "NOW.md");
        File.WriteAllText(now, "# 当前工作台\n## T1　检查\n\n下一步　测试 &amp; 校验\\_项目\n");
        catalog.Remember(b);
        catalog.Remember(a + "\\");
        var list = new Projects(settings).Load();
        Check(list.Count == 2 && list[1].Folder == b && list[0].Folder == a, "Ordering and deduplication");
        Check(list[0].Available && list[0].Name == "示例标题" && list[0].Next == "测试 & 校验_项目", "Metadata");
        Check(list[0].LastOpened.Kind == DateTimeKind.Local, "Local timestamp");
        File.AppendAllText(now, "\n## T2　检查\n下一步　其他\n");
        Check(catalog.Load()[0].Next == "", "Ambiguous next step");
        string index = Path.Combine(settings, "recent-projects.txt");
        string data = File.ReadAllText(index);
        Check(!data.Contains("示例标题") && !data.Contains("校验") && data.Contains(b), "No cached contents");
        File.AppendAllText(index, "invalid\n0\tinvalid\n");
        File.WriteAllText(Path.Combine(a, ".project-assistant.json"), "{broken");
        Reject(() => catalog.Remember(a));
        list = catalog.Load();
        Check(list.Count == 2 && !list[0].Available && list[1].Available, "One damaged workspace");
        catalog.Forget(a);
        Check(File.Exists(now) && catalog.Load().Count == 1, "Removal only affects local list");
        Directory.Move(b, Path.Combine(ext, "moved"));
        Check(!catalog.Load()[0].Available, "Unavailable workspace");
        catalog.Forget(b);
        Check(catalog.Load().Count == 0, "Forget missing directory");
    }

    public static void Main()
    {
        string root = Directory.CreateDirectory(Path.Combine(Path.GetTempPath(), "projects-" +
            Guid.NewGuid().ToString("N"))).FullName;
        try {
            Exercise(root);
            Console.WriteLine("Workspace preferences and recent projects passed.");
        } finally { Directory.Delete(root, true); }
    }
}
