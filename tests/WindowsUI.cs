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
        var intro=Node<TextBlock>("Intro");
        Check(window.CompletedPath==path && Input("FinalPath").Text==path &&
              (status==null ? intro.Visibility==Visibility.Collapsed :
               intro.Visibility==Visibility.Visible && intro.Text.Contains(status)),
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
    static void Specify(string path)
    {
        if (Node<TextBox>("ParentFolder").Visibility==Visibility.Visible) Click("PathMode");
        Check(Input("Location").Visibility==Visibility.Visible,"Manual destination is inaccessible");
        Input("Location").Text=path;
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
        string parent=Path.GetDirectoryName(Path.GetFullPath(path));
        string settings=Path.Combine(parent,"preferences");
        string last=Path.Combine(settings,"last-parent.txt");
        string pinned=Path.Combine(settings,"default-parent.txt");
        string selection=null;
        Action<string,string,string> open=(action,target,projects)=>{
            window=new SetupWindow(RecordLaunch,settings,current=>selection,action,target,projects);
            root=(Grid)window.Content;
        };
        Action reopen=()=>open("create",null,null);

        // A fresh, installed client starts in Projects and separates one-off choices from defaults.
        string destination=Directory.CreateDirectory(Path.Combine(parent,"installation","Projects")).FullName;
        string app=Directory.CreateDirectory(Path.Combine(parent,"installation","App")).FullName;
        open("create",null,destination);
        Check(Input("ParentFolder").Text==destination && !Node<Expander>("Advanced").IsExpanded,
              "Installed client omitted the default folder or exposed advanced fields");
        await window.Probe();
        selection=app;
        Click("Browse");
        Input("ProjectName").Text="试写";
        Check(Input("ParentFolder").Text==app && Input("Location").Text==Path.Combine(app,"试写") &&
              Node<TextBlock>("LocationNote").Text.Contains(Input("Location").Text),
              "Preview did not reflect a one-off choice and the project name");
        await window.Submit();
        Check(window.CompletedPath==null && !Directory.Exists(Input("Location").Text) &&
              Node<Border>("ErrorBox").Visibility==Visibility.Visible && launches.IsEmpty,
              "Application directory accepted a project");
        Input("ProjectName").Text="..";
        await window.Submit();
        Check(Node<TextBlock>("ErrorMessage").Text.Contains("文件夹名"),"Invalid folder name");
        Input("ProjectName").Text="社区步行手册";
        selection=null;
        reopen();
        string initial=Input("Location").Text;
        Check(Path.GetFileName(initial)=="我的项目" && Path.GetFileName(Path.GetDirectoryName(initial))=="Continuo",
              "First launch should keep the original default");
        await window.Probe();
        Check(Node<TextBlock>("Runtime").Text.StartsWith("内置 Python 3."),"Runtime");
        Check(Node<FrameworkElement>("DefaultControls").Visibility==Visibility.Visible,"Missing directory settings");
        Click("SetDefault");
        Check(Input("Location").Text==initial && !File.Exists(pinned) && !File.Exists(last),
              "Cancel or startup changed directory preferences");
        Input("ProjectName").Text="社区步行手册";
        Input("Goal").Text="整理两条路线，交给新会话核对";
        Input("ParentFolder").Text=@"D:\Continuo";
        Check(Node<TextBlock>("Privacy").Text.Contains("默认只整理"),"Missing default privacy notice");
        Check(Node<CheckBox>("Capture").IsEnabled,"Hooks disabled without Python on PATH");
        Check(!Node<TextBlock>("Intro").Text.Contains("教程"),"Unexpected onboarding");
        var autoOpen=Node<CheckBox>("AutoOpen");
        Check(autoOpen.IsChecked==true && autoOpen.IsEnabled,"Open in Codex should default on");
        Check(launches.IsEmpty,"Probe requested a launch");
        Frame("create");
        Node<Expander>("Advanced").IsExpanded=true;
        Frame("advanced");
        Check(Input("Goal").ActualHeight>0,"Advanced options did not expand");
        Specify(path);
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
        Check(Input("Goal").Text.Length==0,"Private goal survived completion");
        reopen();
        await window.Probe();
        Check(Input("Goal").Text.Length==0 && Input("Location").Text==Path.Combine(parent,"我的项目"),
              "New workspaces should be siblings");
        Check(File.ReadAllText(last).Trim()==parent,"Expected only the parent of the successful creation");
        // Simulate a more recent creation elsewhere. The following actions must not overwrite it.
        string elsewhere=Directory.CreateDirectory(Path.Combine(parent,"另一个位置")).FullName;
        File.WriteAllText(last,elsewhere);
        Specify(path);
        await window.Submit();
        Check(Node<Border>("ErrorBox").Visibility==Visibility.Visible,"Reinstall was allowed");
        Check(launches.IsEmpty,"Rejected install triggered a launch");
        Check(File.ReadAllText(last).Trim()==elsewhere,"Failed creation changed the last directory");
        open("check",path,null);
        await window.Probe();
        Check(Input("Location").Text==path && window.CompletedPath==null,"Project menu check target");
        Check(Node<FrameworkElement>("DefaultControls").Visibility==Visibility.Collapsed,"Directory settings during check");
        Check(Node<StackPanel>("NewOptions").Visibility==Visibility.Collapsed,"Create options during check");
        await window.Submit();
        Check(Node<TextBlock>("Report").Text.Contains("工作台可读"),"Diagnose");
        Check(launches.IsEmpty,"Diagnostics triggered a launch");
        Frame("check");
        open("upgrade",path,null);
        await window.Probe();
        Check(Input("Location").Text==path,"Project menu upgrade target");
        Check(Node<FrameworkElement>("DefaultControls").Visibility==Visibility.Collapsed,"Directory settings during upgrade");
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
        Check(window.CompletedPath==path && Node<TextBlock>("Heading").Text=="工作区已升级","Upgrade");
        Check(File.Exists(archive),"No backup");
        Check(launches.IsEmpty,"Upgrade triggered a launch");
        Check(File.ReadAllText(last).Trim()==elsewhere,"Check or upgrade changed the last directory");
        reopen();
        await window.Probe();
        Node<Expander>("Advanced").IsExpanded=true;
        string fixedParent=Directory.CreateDirectory(Path.Combine(parent,"固定 位置")).FullName;
        selection=path;
        Click("SetDefault");
        Check(!File.Exists(pinned) && Node<Border>("ErrorBox").Visibility==Visibility.Visible,
              "A workspace was accepted as the parent of another workspace");
        selection=elsewhere;
        Click("SetDefault");
        Check(File.ReadAllText(pinned).Trim()==elsewhere,"Initial pin did not persist");
        selection=fixedParent;
        Input("ProjectName").Text="新项目";
        Click("SetDefault");
        Check(Input("Location").Text==Path.Combine(fixedParent,"新项目"),"Pin did not apply to the current name");
        Input("ProjectName").Text="社区步行手册";
        Check(Input("Location").Text==Path.Combine(fixedParent,"社区步行手册"),"Name did not follow the pinned parent");
        selection=null;
        Click("SetDefault");
        Check(File.ReadAllText(pinned).Trim()==fixedParent,"Cancel removed the pinned directory");
        Specify(@"D:\项目\社区步行手册");
        Frame("pinned");
        string retained=path+"-hooks";
        Input("Location").Text=retained;
        Input("ProjectName").Text="临时项目";
        Check(Input("Location").Text==retained,"Name change replaced a manually edited location");
        Node<CheckBox>("AutoOpen").IsChecked=true;
        var hooks=Node<CheckBox>("Capture");
        hooks.IsChecked=true;
        hooks.RaiseEvent(new RoutedEventArgs(Button.ClickEvent,hooks));
        Check(Node<TextBlock>("Privacy").Text.Contains("明文"),"Missing privacy notice");
        launchFailure=new FileNotFoundException();
        await window.Submit();
        ExpectLaunch(retained);
        CheckResult(retained,"未找到");
        Check(File.ReadAllText(last).Trim()==parent,"Successful creation with failed launch did not update recent parent");
        Check(File.Exists(Path.Combine(retained,".codex","hooks.json")),"Hooks not configured");
        string notice=Node<TextBlock>("Report").Text;
        Check(notice.Contains("设置 → Hooks") && notice.Contains("审阅") && notice.Contains("四条命令") &&
              notice.Contains("信任") && notice.Contains("新开对话"),"Missing review steps");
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
        Check(hooks.IsChecked==false,"Capture consent survived completion");
        reopen();
        await window.Probe();
        Check(Node<CheckBox>("Capture").IsChecked==false,"Capture consent carried into a second workspace");
        Check(Input("Location").Text==Path.Combine(fixedParent,"我的项目"),"Temporary location displaced pinned parent");
        string manual=path+"-manual";
        Input("ParentFolder").Text=parent;
        Input("ProjectName").Text=Path.GetFileName(manual);
        Check(Input("Location").Text==manual,"Auto-generated path changed");
        Node<CheckBox>("AutoOpen").IsChecked=false;
        await window.Submit();
        Check(launches.IsEmpty && !Node<TextBlock>("Intro").Text.Contains("已请求"),"Opt-out ignored");
        Check(Input("FinalPath").Text==manual,"Opt-out prevented creation");
        await window.Submit();
        ExpectLaunch(manual);
        CheckResult(manual,"已请求");
        reopen();
        Check(Input("Location").Text==Path.Combine(fixedParent,"我的项目") &&
              Node<Button>("FollowLast").Visibility==Visibility.Visible,"Pinned parent did not survive restart");
        Input("ProjectName").Text="后续项目";
        Click("FollowLast");
        Check(Input("Location").Text==Path.Combine(parent,"后续项目"),"Unpin did not restore recent parent");
        reopen();
        Input("ProjectName").Text="下一个项目";
        Check(Input("Location").Text==Path.Combine(parent,"下一个项目"),"Recent parent did not survive restart");
        File.WriteAllText(pinned,Path.Combine(parent,"不存在的目录"));
        reopen();
        Check(Input("Location").Text==Path.Combine(parent,"我的项目"),"Unavailable pin blocked recent parent");
        File.WriteAllText(last,"invalid\0path");
        reopen();
        Check(Input("Location").Text==initial,"Invalid preferences blocked initial fallback");

        // An unavailable settings directory must not turn an installed workspace into a failure.
        settings=Path.Combine(parent,"blocked-settings");
        File.WriteAllText(settings,"occupied");
        reopen();
        await window.Probe();
        selection=fixedParent;
        Click("SetDefault");
        Check(Input("Location").Text==initial && Node<Border>("ErrorBox").Visibility==Visibility.Visible,
              "Failed save appeared to change the pinned parent");
        string unsaved=path+"-no-settings";
        Specify(unsaved);
        Node<CheckBox>("AutoOpen").IsChecked=false;
        await window.Submit();
        CheckResult(unsaved,null);
        Check(Node<TextBlock>("ResultNote").Text.Contains("未能记住") && launches.IsEmpty,
              "Missing notice about unavailable preferences");
        Check(window.CompletedPath==unsaved,"Failed preference save hid the created workspace");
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
