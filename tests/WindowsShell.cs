// Exercise the two shipping assemblies without displaying windows or changing user preferences.
// Redirect the per-user uninstall key and the desktop to an isolated test target.
using Microsoft.Win32;
using System;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

static class WindowsShell
{
    const BindingFlags Instance = BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;
    static object New(Assembly asm, string type, params object[] args)
    {
        return Activator.CreateInstance(asm.GetType("Continuo." + type, true), Instance, null, args, null);
    }

    static Task Call(object window, string method, params object[] args)
    {
        return (Task)window.GetType().GetMethod(method, Instance).Invoke(window, args);
    }

    static void Check(bool valid, string message)
    {
        if (!valid) throw new Exception(message);
    }

    static void Frame(Grid grid, string file, int width, int height)
    {
        grid.Measure(new Size(width, height));
        grid.Arrange(new Rect(0, 0, width, height));
        grid.UpdateLayout();
        grid.Dispatcher.Invoke(new Action(() => { }), DispatcherPriority.ApplicationIdle);
        var pane = (Border)grid.FindName("Pane");
        Check(VisualTreeHelper.GetClip(pane.Child) == null, "The panel is clipped: " + file);
        var image = new RenderTargetBitmap(width, height, 96, 96, PixelFormats.Pbgra32);
        image.Render(grid);
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(image));
        using (var output = File.Create(file + ".png")) encoder.Save(output);
    }

    static async Task Exercise(string installer, string key, string folder)
    {
        string root = Path.Combine(folder, "测试安装 & 作品");
        string desktop = Directory.CreateDirectory(Path.Combine(folder, "桌面")).FullName;
        string settings = Path.Combine(folder, "local-settings"), library = Path.Combine(root, "Projects");
        var package = Assembly.Load(File.ReadAllBytes(installer));
        var target = New(package, "Deployment+Target", key, desktop);
        var backend = package.GetType("Continuo.Deployment");
        var install = backend.GetMethod("Install", BindingFlags.Static | BindingFlags.NonPublic);
        string started = null, installed = null;
        var setup = (Window)New(package, "InstallWindow", root, false,
            new Func<string,bool,string>((path, link) => {
                installed = (string)install.Invoke(null, new object[] { target, path, link });
                return installed;
            }), new Action<string>(exe => started = exe));
        var frame = (Grid)setup.Content;
        var controls = (Grid)((Border)frame.FindName("Pane")).Child;
        Frame(frame,"install",786,514);
        Check(((TextBlock)controls.FindName("DefaultProjects")).Text.Contains(library),"Missing project path");
        await Call(setup,"Submit");
        Check(installed == Path.Combine(root, "App", "Continuo.exe") && File.Exists(installed),
            "Install failed: " + ((TextBlock)frame.FindName("Message")).Text);
        Check(Directory.Exists(library) && File.Exists(Path.Combine(desktop,"Continuo.lnk")),"No library or shortcut");
        Frame(frame,"ready",786,514);
        Check(((TextBlock)frame.FindName("HeroTitle")).Text=="安装完成" &&
              ((TextBlock)frame.FindName("Subtitle")).Visibility==Visibility.Collapsed &&
              ((TextBlock)controls.FindName("InstallText")).Text=="打开 Continuo" &&
              ((TextBox)controls.FindName("Executable")).Text==installed, "Unexpected installation summary");
        await Call(setup,"Submit");
        Check(started == installed, "Launch did not use installed client");
        var upgrade = (Window)New(package, "InstallWindow", root, true,
            new Func<string,bool,string>((path, link) => (string)install.Invoke(null, new object[] { target, path, link })),
            new Action<string>(exe => started = exe));
        frame = (Grid)upgrade.Content;
        Frame(frame,"update",786,514);
        await Call(upgrade,"Submit");
        Frame(frame,"updated",786,514);
        Check(((TextBlock)frame.FindName("HeroTitle")).Text=="更新完成" &&
              ((TextBlock)frame.FindName("Subtitle")).Visibility==Visibility.Collapsed, "Unexpected update summary");
        string digest;
        using (var registered = Registry.CurrentUser.OpenSubKey(key))
            digest = (string)registered.GetValue("ContinuoAppSHA256");
        File.Copy(installed, "Continuo.exe");
        var client = Assembly.Load(File.ReadAllBytes(installed));
        string opened = null;
        var window = (Window)New(client,"HomeWindow",settings,library,new Action<string>(p => opened = p));
        frame = (Grid)window.Content;
        controls = (Grid)((Border)frame.FindName("Pane")).Child;
        await Call(window,"Reload",null,null);
        Frame(frame,"welcome",930,640);
        Check(((TextBlock)frame.FindName("HeroCommand")).Text=="新建项目","Not first launch");
        string last = null;
        foreach (var name in new [] { "城市声音档案", "独立出版计划", "社区步行手册", "雾港来信" }) {
            last = Directory.CreateDirectory(Path.Combine(library,name)).FullName;
            File.WriteAllText(Path.Combine(last,"PROJECT.md"),"# "+name);
            File.WriteAllText(Path.Combine(last,".project-assistant.json"),
                "{\"product\":\"project-assistant\",\"managed\":{},\"auto_memory\":false}");
            File.WriteAllText(Path.Combine(last,"NOW.md"),"# 当前工作台\n\n## T1　测试\n\n下一步　核对试玩版的三条结局路线");
            await Call(window,"Reload",last,null);
            if (name=="城市声音档案") {
                Frame(frame,"single",930,484);
                Check(((TextBlock)controls.FindName("SectionTitle")).Visibility==Visibility.Collapsed,
                    "Single project has an empty section");
            }
        }
        Frame(frame,"library",930,640);
        var rows = (StackPanel)controls.FindName("Rows");
        Check(rows.ActualHeight >= 200 && VisualTreeHelper.GetClip(rows) == null &&
              rows.ActualHeight <= controls.ActualHeight, "Project rows clipped");
        Check(((TextBlock)frame.FindName("HeroTitle")).Text=="雾港来信" &&
              ((TextBlock)frame.FindName("Subtitle")).Text.Contains("试玩版") &&
              rows.Children.Count==3,"Project list or preview missing");
        var item=window.GetType().GetField("recent",Instance).GetValue(window);
        await Call(window,"Open",item);
        Check(opened==last, "Wrong project sent to the desktop");
        Check(((Border)frame.FindName("Notice")).Visibility==Visibility.Collapsed, "Successful handoff left a notice");
        window.GetType().GetMethod("ShowSettings",Instance).Invoke(window,null);
        Frame(frame,"settings",930,640);
        ((CheckBox)controls.FindName("ShowStep")).IsChecked=false;
        await Call(window,"SaveSettings");
        Check(((TextBlock)frame.FindName("Subtitle")).Text.EndsWith("雾港来信"),"Hidden preview should use location");
        Frame(frame,"narrow",650,460);
        var engine = client.GetType("Continuo.Engine").GetMethod("Run");
        var state = (TextBlock)controls.FindName("ArchiveState");
        var steps = (StackPanel)controls.FindName("ArchiveSteps");
        foreach (bool enabled in new[] { true, false }) {
            string name = enabled ? "城市漫游笔记" : "摘要示例";
            string project = Path.Combine(library,name);
            var arguments = enabled ? new[] { project, "--name="+name, "--auto-memory" } :
                                      new[] { project, "--name="+name };
            await Task.Run(() => engine.Invoke(null, new object[] { arguments }));
            await Call(window,"Reload",project,null);
            item = window.GetType().GetField("recent",Instance).GetValue(window);
            await Call(window,"ShowArchive",item);
            Check(((TextBlock)controls.FindName("ArchiveName")).Text == name &&
                  ((TextBlock)frame.FindName("SettingsText")).Text == "返回","Wrong project or no back action");
            Check(steps.Visibility == (enabled ? Visibility.Visible : Visibility.Collapsed) &&
                  state.Text == (enabled ? "已配置关键对话留档" : "摘要模式"),
                  "Wrong archive view: " + state.Text + " " + ((TextBlock)controls.FindName("ArchiveDetail")).Text);
            Frame(frame,enabled ? "archive" : "summary",930,640);
            if (enabled) {
                Frame(frame,"archive-narrow",650,460);
                File.WriteAllText(Path.Combine(project,".codex","hooks.json"),"{}");
                await Call(window,"ShowArchive",item);
                Check(steps.Visibility == Visibility.Collapsed && state.Text == "需要检查工作区",
                      "Offered to trust a modified configuration");
            }
            Check(!File.Exists(Path.Combine(project,"memory","hooks-guide-reply-v1")),
                  "Manual review consumed the first reply");
            await Call(window,"Back");
            Check(((StackPanel)controls.FindName("Shelf")).Visibility == Visibility.Visible &&
                  ((StackPanel)controls.FindName("Archive")).Visibility == Visibility.Collapsed, "Back failed");
        }
        backend.GetMethod("Remove",BindingFlags.Static|BindingFlags.NonPublic).Invoke(null,
            new object[] {target,root,digest});
        Check(!File.Exists(installed) && File.Exists(Path.Combine(last,"PROJECT.md")),"Uninstall changed projects");
        Console.WriteLine("Installation, standalone launcher, project index, settings and uninstall passed");
    }

    [STAThread]
    public static int Main(string[] args)
    {
        int result=1;
        string key=@"Software\ContinuoShellTest-"+Guid.NewGuid().ToString("N");
        var dispatcher=Dispatcher.CurrentDispatcher;
        SynchronizationContext.SetSynchronizationContext(new DispatcherSynchronizationContext(dispatcher));
        Console.OutputEncoding=new System.Text.UTF8Encoding(false);
        dispatcher.BeginInvoke(new Action(async delegate {
            try { await Exercise(args[0],key,Environment.CurrentDirectory); result=0; }
            catch(Exception ex){ Console.Error.WriteLine(ex.ToString()); }
            finally { Registry.CurrentUser.DeleteSubKey(key,false); dispatcher.InvokeShutdown(); }
        }));
        Dispatcher.Run();
        return result;
    }
}
