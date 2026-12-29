// Drive actual installed WPF controls on a dispatcher, never open a visible window.
using System;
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
        window=new SetupWindow();
        root=(Grid)window.Content;
        await window.Probe();
        Check(Node<TextBlock>("Runtime").Text.StartsWith("内置 Python 3."),"Runtime");
        Input("ProjectName").Text="社区步行手册";
        Input("Goal").Text="整理两条路线，交给新会话核对";
        Input("Location").Text=@"D:\Continuo\社区步行手册";
        Check(Node<TextBlock>("Privacy").Text.Contains("默认只整理"),"Missing default privacy notice");
        Check(Node<CheckBox>("Capture").IsEnabled,"Hooks disabled without Python on PATH");
        Check(!Node<TextBlock>("Intro").Text.Contains("教程"),"Unexpected onboarding");
        Frame("create");
        Input("Location").Text=path;
        await window.Submit();
        Frame("finish");
        Check(Node<TextBlock>("Heading").Text=="工作区已创建","Create");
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
        Click("CheckTab");
        await window.Submit();
        Check(Node<TextBlock>("Report").Text.Contains("工作台可读"),"Diagnose");
        Frame("check");
        Click("UpgradeTab");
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
        Click("CreateTab");
        Input("Location").Text=path+"-hooks";
        var hooks=Node<CheckBox>("Capture");
        hooks.IsChecked=true;
        hooks.RaiseEvent(new RoutedEventArgs(Button.ClickEvent,hooks));
        Check(Node<TextBlock>("Privacy").Text.Contains("明文"),"Missing privacy notice");
        await window.Submit();
        Check(File.Exists(Path.Combine(path+"-hooks",".codex","hooks.json")),"Hooks not configured");
        string notice=Node<TextBlock>("Report").Text;
        Check(notice.Contains("审阅") && notice.Contains("首次提问") && notice.Contains("信任"),"Missing review notice");
        Check(!notice.Contains("教程"),"Unexpected onboarding in Hooks notice");
        Frame("hooks");
        Click("CreateTab");
        Check(hooks.IsChecked==false,"Capture consent carried into a second workspace");
        Check(Input("Location").Text!=path+"-hooks","Previous project location was reused");
        Console.WriteLine("Creation, diagnostics, backup, upgrade and separate project settings passed");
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
