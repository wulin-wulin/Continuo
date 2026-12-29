// Drive actual installed WPF controls on a dispatcher, never open a visible window.
using System;
using System.Collections.Concurrent;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Continuo;

public static class WindowsUI
{
    static SetupWindow window;
    static Grid root;
    static readonly ConcurrentQueue<string> launches=new ConcurrentQueue<string>();
    static Exception launchFailure;

    // The callback can run on a worker. Never invoke the installed desktop client.
    static void RecordLaunch(string path)
    {
        bool complete=File.Exists(Path.Combine(path,".project-assistant.json")) &&
                      File.Exists(Path.Combine(path,"memory","desk.sqlite3"));
        launches.Enqueue(complete ? path : "<workspace not ready>");
        if (launchFailure!=null) throw launchFailure;
    }

    static void ExpectLaunch(string path)
    {
        string actual;
        Check(launches.TryDequeue(out actual) && actual==path && launches.IsEmpty,
              "Expected one launch for "+path+", received "+actual);
    }

    static void CheckResult(string path, string status)
    {
        Check(Node<TextBlock>("Heading").Text=="工作区已创建","Create");
        Check(Input("FinalPath").Text==path && Node<TextBlock>("Intro").Text.Contains(status),
              "Missing completion state: "+status);
        Check(Node<Button>("Primary").IsEnabled && (string)Node<Button>("Primary").Content=="在 Codex 中打开",
              "Missing manual Codex action");
        foreach (var name in new[]{"OpenFolder","CopyPath"})
            Check(Node<Button>(name).Visibility==Visibility.Visible && Node<Button>(name).IsEnabled,
                  "Missing manual fallback: "+name);
    }

    static T Node<T>(string name) where T:FrameworkElement { return (T)root.FindName(name); }
    static TextBox Input(string id) { return Node<TextBox>(id); }
    static void Click(string id) {
        var b=Node<Button>(id);
        b.RaiseEvent(new RoutedEventArgs(Button.ClickEvent,b));
    }
    static void Frame(string file)
    {
        root.Measure(new Size(930,636));
        root.Arrange(new Rect(0,0,930,636));
        root.UpdateLayout();
        var image=new RenderTargetBitmap(930,636,96,96,PixelFormats.Pbgra32);
        image.Render(root);
        var encoder=new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(image));
        using(var output=File.Create(file+".png")) encoder.Save(output);
    }
    static void Check(bool pass,string issue)
    {
        if(!pass) throw new Exception(issue+" "+Node<TextBlock>("ErrorMessage").Text);
    }

    static async Task Exercise(string path)
    {
        window=new SetupWindow(RecordLaunch);
        root=(Grid)window.Content;
        await window.Probe();
        Check(Node<TextBlock>("Runtime").Text.StartsWith("内置 Python 3."),"Runtime");
        Input("ProjectName").Text="社区步行手册";
        Input("Goal").Text="整理两条路线，交给新会话核对";
        Input("Location").Text=@"D:\Continuo\社区步行手册";
        Check(Node<TextBlock>("Privacy").Text.Contains("默认只整理"),"Missing default privacy notice");
        Check(Node<CheckBox>("Capture").IsEnabled,"Hooks disabled without Python on PATH");
        Check(!Node<TextBlock>("Intro").Text.Contains("教程"),"Unexpected onboarding");
        var autoOpen=Node<CheckBox>("AutoOpen");
        Check(autoOpen.IsChecked==true && autoOpen.IsEnabled,"Open in Codex should default on");
        Check(launches.IsEmpty,"Probe requested a launch");
        Frame("create");
        Input("Location").Text=path;
        // Windows TEMP may use an 8.3 alias. Exercise that input, then compare the expanded path.
        path=Path.GetFullPath(path);
        var creating=window.Submit();
        await window.Submit(); // Ignore another submit while the installer is busy.
        await creating;
        ExpectLaunch(path);
        CheckResult(path,"已请求");
        Frame("finish");
        Check(File.Exists(Path.Combine(path,"memory","desk.sqlite3")),"Missing desk");
        Check(File.Exists(Path.Combine(path,".continuo","python","python.exe")),"Missing local runtime");
        Check(!File.Exists(Path.Combine(path,".codex","hooks.json")),"Unexpected Hooks");
        string summary=Node<TextBlock>("Report").Text;
        Check(summary.Contains("摘要模式") && !summary.Contains("审阅") && !summary.Contains("教程"),"Summary notice");
        Click("CreateTab");
        Check(Input("Goal").Text.Length==0 && Input("Location").Text!=path,"Old project setup persisted");
        Input("Location").Text=path;
        await window.Submit();
        Check(Node<Border>("ErrorBox").Visibility==Visibility.Visible,"Reinstall was allowed");
        Check(launches.IsEmpty,"Rejected install triggered a launch");
        Click("CheckTab");
        Check(Node<StackPanel>("NewOptions").Visibility==Visibility.Collapsed,"Create options during check");
        await window.Submit();
        Check(Node<TextBlock>("Report").Text.Contains("工作台可读"),"Diagnose");
        Check(launches.IsEmpty,"Diagnostics triggered a launch");
        Frame("check");
        Click("UpgradeTab");
        Check(Node<StackPanel>("NewOptions").Visibility==Visibility.Collapsed,"Create options during upgrade");
        var backup=Node<CheckBox>("Backup");
        backup.IsChecked=false;
        Input("Location").Text=path+"-other";
        Check(backup.IsChecked==true,"Backup choice leaked to a different workspace");
        Input("Location").Text=path;
        Check(!Node<TextBlock>("BackupNote").Text.Contains("教程"),"Retired feature in backup notice");
        Frame("upgrade");
        string archive=Input("BackupPath").Text;
        await window.Submit();
        Check(Node<TextBlock>("Heading").Text=="工作区已升级","Upgrade");
        Check(File.Exists(archive),"No backup");
        Check(launches.IsEmpty,"Upgrade triggered a launch");
        Click("CreateTab");
        string retained=path+"-hooks";
        Input("Location").Text=retained;
        autoOpen.IsChecked=true;
        var hooks=Node<CheckBox>("Capture");
        hooks.IsChecked=true;
        hooks.RaiseEvent(new RoutedEventArgs(Button.ClickEvent,hooks));
        Check(Node<TextBlock>("Privacy").Text.Contains("明文"),"Missing privacy notice");
        launchFailure=new FileNotFoundException();
        await window.Submit();
        ExpectLaunch(retained);
        CheckResult(retained,"未找到");
        Check(File.Exists(Path.Combine(retained,".codex","hooks.json")),"Hooks not configured");
        string notice=Node<TextBlock>("Report").Text;
        Check(notice.Contains("审阅") && notice.Contains("首次提问") && notice.Contains("信任"),"Missing review notice");
        Check(!notice.Contains("教程"),"Unexpected onboarding in Hooks notice");
        Frame("unavailable");
        launchFailure=new InvalidOperationException();
        await window.Submit();
        ExpectLaunch(retained);
        CheckResult(retained,"未能");
        launchFailure=null;
        await window.Submit();
        ExpectLaunch(retained);
        CheckResult(retained,"已请求");
        Check(Node<TextBlock>("Report").Text==notice,"Retry changed Hooks notice");
        Frame("hooks");
        Click("CreateTab");
        Check(hooks.IsChecked==false,"Capture consent carried into a second workspace");
        Check(Input("Location").Text!=path+"-hooks","Previous project location was reused");
        string manual=path+"-manual";
        Input("Location").Text=manual;
        autoOpen.IsChecked=false;
        await window.Submit();
        Check(launches.IsEmpty && !Node<TextBlock>("Intro").Text.Contains("已请求"),"Opt-out ignored");
        Check(Input("FinalPath").Text==manual,"Opt-out prevented creation");
        await window.Submit();
        ExpectLaunch(manual);
        CheckResult(manual,"已请求");
        Console.WriteLine("Creation, diagnostics, upgrade, automatic and manual Codex launch requests passed");
    }

    [STAThread]
    public static int Main(string[] args)
    {
        int result=1;
        var dispatcher=Dispatcher.CurrentDispatcher;
        SynchronizationContext.SetSynchronizationContext(new DispatcherSynchronizationContext(dispatcher));
        Console.OutputEncoding=new System.Text.UTF8Encoding(false);
        dispatcher.BeginInvoke(new Action(async delegate {
            try { await Exercise(args[0]); result=0; }
            catch(Exception e){ Console.Error.WriteLine(e.ToString()); }
            finally { dispatcher.InvokeShutdown(); }
        }));
        Dispatcher.Run();
        return result;
    }
}
