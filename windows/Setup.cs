using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Forms = System.Windows.Forms;

namespace Continuo
{
    public sealed class SetupWindow : Window
    {
        enum Mode { Create, Upgrade, Check }
        static readonly string[] TabNames = { "CreateTab", "UpgradeTab", "CheckTab" };
        static readonly string[] Titles = { "新建工作区", "升级工作区", "检查工作区" };
        static readonly string[] Intro = {
            "在 Codex 中打开同一工作区，不同对话就能接续项目进度。",
            "保留项目资料、任务、记忆和留档设置。请先等所有会话完成写入和问答配对。",
            "只读检查本地工作区的安装文件、记忆库和 Hooks 状态。不会显示对话正文。"
        };
        readonly Grid form;
        readonly string parent;
        readonly string[] paths = new string[3];
        Mode mode;
        bool busy, ready, completed, autoPath = true, changing;
        string backupOverride;
        readonly string version;
        readonly Action<string> openProject;
        Task<string> pendingOpen;

        static Stream Resource(string name)
        {
            Stream source = typeof(SetupWindow).Assembly.GetManifestResourceStream(name);
            if (source == null) throw new InvalidDataException("安装程序缺少必要文件，请重新获取安装包。");
            return source;
        }

        public SetupWindow() : this(CodexDesktop.Open) { }

        public SetupWindow(Action<string> openProject)
        {
            if (openProject == null) throw new ArgumentNullException("openProject");
            this.openProject = openProject;
            version = typeof(SetupWindow).Assembly.GetName().Version.ToString(3);
            Title = "Continuo   ·   工作区助手";
            Width = Math.Min(948, SystemParameters.WorkArea.Width);
            Height = Math.Min(688, SystemParameters.WorkArea.Height);
            MinWidth = Math.Min(750, Width);
            MinHeight = Math.Min(490, Height);
            WindowStartupLocation = WindowStartupLocation.CenterScreen;
            using (Stream source = Resource("Setup.xaml")) form = (Grid)XamlReader.Load(source);
            Content = form;
            using (Stream source = Resource("Brand.png"))
            {
                var brand = new BitmapImage();
                brand.BeginInit();
                brand.CacheOption = BitmapCacheOption.OnLoad;
                brand.StreamSource = source;
                brand.EndInit();
                brand.Freeze();
                Find<Image>("Brand").Source = brand;
            }
            parent = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
            if (String.IsNullOrEmpty(parent)) parent = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            parent = Path.Combine(parent, "Continuo");
            Label("VersionTag", "Continuo   v" + version);
            Box("ProjectName").Text = "我的项目";
            paths[0] = DefaultPath();
            for (int i = 0; i < 3; i++)
            {
                Mode choice = (Mode)i;
                Btn(TabNames[i]).Click += (s,e) => SelectMode(choice);
            }
            Box("Location").TextChanged += (s,e) => {
                if (changing) return;
                if (mode == Mode.Create) autoPath = false;
                paths[(int)mode] = Box("Location").Text;
                if (mode == Mode.Upgrade) {
                    backupOverride = null;
                    Toggle("Backup").IsChecked=true;
                    UpdateBackup();
                }
                Show("Findings", false);
                if (ready) Show("ErrorBox", false);
            };
            Box("ProjectName").TextChanged += (s,e) => {
                if (autoPath && mode == Mode.Create) SetPath(DefaultPath());
            };
            Btn("Browse").Click += (s,e) => Browse();
            Btn("ChooseBackup").Click += (s,e) => ChooseBackup();
            Toggle("Backup").Click += (s,e) => UpdateBackup();
            Toggle("Capture").Click += (s,e) => UpdatePrivacy();
            Btn("Primary").Click += async (s,e) => await Submit();
            Btn("OpenFolder").Click += (s,e) => {
                try {
                    string folder=Box("FinalPath").Text;
                    if (!Directory.Exists(folder)) throw new IOException("该工作区已移动，请核对新位置。");
                    Process.Start(new ProcessStartInfo(folder){UseShellExecute=true,Verb="open"});
                } catch(Exception ex) { Error(ex.Message); }
            };
            Btn("CopyPath").Click += (s,e) => {
                try { Clipboard.SetText(Box("FinalPath").Text); Btn("CopyPath").Content = "路径已复制"; }
                catch (Exception) { Error("暂时无法使用剪贴板，请选中上面的路径复制。"); }
            };
            Closing += (s,e) => {
                if (busy) { e.Cancel = true; Label("Footer","请等待操作结束后再关闭。"); }
            };
            SelectMode(Mode.Create);
            ContentRendered += async (s,e) => { if (!ready && !busy) await Probe(); };
        }

        T Find<T>(string name) where T:FrameworkElement { return (T)form.FindName(name); }
        TextBox Box(string name) { return Find<TextBox>(name); }
        Button Btn(string name) { return Find<Button>(name); }
        CheckBox Toggle(string name) { return Find<CheckBox>(name); }
        void Label(string name, string text) { Find<TextBlock>(name).Text = text; }
        void Show(string name,bool visible) {
            Find<FrameworkElement>(name).Visibility = visible ? Visibility.Visible : Visibility.Collapsed;
        }
        void Error(string message) {
            Label("ErrorMessage",message);
            Show("ErrorBox",true);
        }
        void Lock(bool value,string status)
        {
            busy = value;
            Find<StackPanel>("Fields").IsEnabled = !busy;
            Find<StackPanel>("Nav").IsEnabled = !busy;
            Btn("Primary").IsEnabled = !busy;
            if (busy) { Btn("Primary").Content = status; Show("ErrorBox",false); }
            else Actions();
        }
        void Actions()
        {
            if (busy) return;
            string action = mode == Mode.Create ? "创建工作区" :
                            mode == Mode.Check ? "开始检查" :
                            Toggle("Backup").IsChecked == true ? "备份并升级" : "升级工作区";
            Btn("Primary").Content = !ready ? "重新检测" : completed ? "在 Codex 中打开" : action;
            Label("Footer", completed ? "如果项目没有出现，可复制路径，在 Codex 中手动添加。" :
                !ready ? "运行环境随安装包提供，无需另装 Python。" :
                mode == Mode.Check ? "检查结果仅在本窗口显示。" :
                mode == Mode.Upgrade ? "如发现程序文件被修改，将停止升级。" :
                "内置运行环境仅保存在工作区，不更改系统设置。");
        }

        string DefaultPath()
        {
            string name = Box("ProjectName").Text.Trim();
            if (String.IsNullOrEmpty(name) || name.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 ||
                name.EndsWith(".") || name.Length > 80) name = "我的项目";
            return Path.Combine(parent, name);
        }
        void SetPath(string path)
        {
            changing = true;
            paths[(int)mode] = path ?? "";
            Box("Location").Text = paths[(int)mode];
            changing = false;
        }
        void SelectMode(Mode next)
        {
            if (busy) return;
            mode = next;
            completed = false;
            pendingOpen = null;
            for (int i=0; i<3; i++) Btn(TabNames[i]).Tag = i == (int)mode ? "active" : "";
            Label("Heading", Titles[(int)mode]);
            Label("Intro", Intro[(int)mode]);
            Show("NewName",mode == Mode.Create);
            Show("NewOptions",mode == Mode.Create);
            Show("UpgradeOptions",mode == Mode.Upgrade);
            Show("Result",false);
            Show("Fields",true);
            Show("Findings",false);
            if (ready) Show("ErrorBox",false);
            SetPath(paths[(int)mode]);
            Label("LocationLabel",mode == Mode.Create ? "工作区位置" : "已有工作区");
            Label("LocationNote",mode == Mode.Create ?
                "请选择新目录或空文件夹。已有资料可以留在原处。" :
                "请选择包含 PROJECT.md 和 .project-assistant.json 的工作区根目录。");
            if (mode == Mode.Upgrade) {
                backupOverride=null;
                Toggle("Backup").IsChecked=true;
                UpdateBackup();
            }
            UpdatePrivacy();
            Actions();
            Find<ScrollViewer>("ContentScroll").ScrollToTop();
        }
        void UpdatePrivacy()
        {
            Label("Privacy", Toggle("Capture").IsChecked == true ?
                "需要你在 Codex 中审阅并确认信任。选中的对话原文以明文保存在工作区。" :
                "默认只整理任务和记忆摘要，不自动保存对话原文。之后也可以开启留档。");
        }
        string Target()
        {
            string raw=Box("Location").Text.Trim();
            if (raw.Length < 4 || raw[1] != ':' || (raw[2] != '\\' && raw[2] != '/') || !Char.IsLetter(raw[0]))
                throw new InvalidOperationException("请选择本机磁盘上的完整工作区路径。");
            string path=Path.GetFullPath(raw).TrimEnd('\\');
            if(path.Length<4 || path.EndsWith(".") || path.IndexOf(':',2)>=0)
                throw new InvalidOperationException("请为项目选择单独的本机目录。");
            return path;
        }
        void UpdateBackup()
        {
            bool requested=Toggle("Backup").IsChecked == true;
            Show("BackupChooser",requested);
            Label("BackupNote",requested ?
                "明文 ZIP 备份包含项目资料、任务、记忆和受管文件，请妥善保管。其他项目文件需另行备份。" :
                "本次不生成备份。请确认已有可用的私有备份，并保留项目原文件。");
            try {
                string home=Target();
                Box("BackupPath").Text=backupOverride ?? Path.Combine(Path.GetDirectoryName(home),
                    Path.GetFileName(home)+"-Continuo-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".zip");
            } catch (Exception) { Box("BackupPath").Text=""; }
            Actions();
        }
        void Browse()
        {
            try {
                using (var dialog=new Forms.FolderBrowserDialog())
                {
                    dialog.Description = mode==Mode.Create ? "选择新工作区的空文件夹" : "选择已有的工作区根目录";
                    dialog.ShowNewFolderButton = mode==Mode.Create;
                    if (Directory.Exists(Box("Location").Text)) dialog.SelectedPath=Box("Location").Text;
                    if(dialog.ShowDialog(new PickerParent(this))==Forms.DialogResult.OK)
                        Box("Location").Text=dialog.SelectedPath;
                }
            } catch (Exception e) { Error(e.Message); }
        }
        sealed class PickerParent : Forms.IWin32Window
        {
            public IntPtr Handle {get;private set;}
            public PickerParent(Window window) { Handle=new System.Windows.Interop.WindowInteropHelper(window).Handle; }
        }
        void ChooseBackup()
        {
            try {
                var dialog=new Microsoft.Win32.SaveFileDialog {
                    Title="选择新的备份位置", AddExtension=true, DefaultExt=".zip", Filter="ZIP 备份|*.zip",
                    FileName=Path.GetFileName(Box("BackupPath").Text), OverwritePrompt=false
                };
                if (dialog.ShowDialog(this)==true)
                {
                    if(File.Exists(dialog.FileName)) { Error("同名备份已存在，请选择新文件名。"); return; }
                    backupOverride=dialog.FileName;
                    UpdateBackup();
                    Show("ErrorBox",false);
                }
            } catch (Exception e) {Error(e.Message);}
        }

        public async Task Probe()
        {
            if (busy) return;
            Lock(true,"正在校验…");
            try {
                string runtime=await Task.Run(()=>Engine.Probe());
                UpdatePrivacy();
                Label("Runtime",runtime);
                Find<System.Windows.Shapes.Ellipse>("StatusDot").Fill=new SolidColorBrush(Color.FromRgb(42,150,124));
                ready=true;
            } catch (Exception e) {
                ready=false;
                Label("Runtime","内置环境未就绪");
                Find<System.Windows.Shapes.Ellipse>("StatusDot").Fill=Brushes.DarkOrange;
                Error(e.Message);
            } finally { Lock(false,""); }
        }
        string LaunchStatus(string folder)
        {
            try {
                openProject(folder);
                return "已请求 Codex 打开这个项目。确认目录后，就可以开始对话。";
            } catch (DirectoryNotFoundException) {
                return "未能打开工作区。请检查项目目录是否已移动，或文件是否完整。";
            } catch (FileNotFoundException) {
                return "未找到 Codex 桌面应用。工作区已保留，安装 Codex 后可在这里重试。";
            } catch (Exception) {
                return "未能启动 Codex。工作区已保留，请重试或在 Codex 中手动添加下方目录。";
            }
        }

        async Task RequestOpen()
        {
            string path=Box("FinalPath").Text;
            Lock(true,"正在打开…");
            // A stuck desktop activation must not block the installer or send duplicate requests.
            if (pendingOpen == null || pendingOpen.IsCompleted)
                pendingOpen=Task.Run(()=>LaunchStatus(path));
            Task finished=await Task.WhenAny(pendingOpen, Task.Delay(8000));
            Label("Intro", finished == pendingOpen ? await pendingOpen :
                "Codex 暂未响应。工作区已保留，可以复制下方路径手动添加。");
        }

        public async Task Submit()
        {
            if (busy) return;
            if (!ready) { await Probe(); return; }
            if (completed) {
                try { await RequestOpen(); }
                finally { Lock(false,""); }
                return;
            }
            Show("ErrorBox",false);
            Show("Findings",false);
            string backup=null;
            try {
                string path=Target();
                bool launchAfterCreate=mode==Mode.Create && Toggle("AutoOpen").IsChecked==true;
                if(mode==Mode.Check){
                    Lock(true,"正在检查…");
                    string report=await Task.Run(()=>Engine.Diagnose(path));
                    Label("Report",report);
                    Show("Findings",true);
                    Find<ScrollViewer>("ContentScroll").ScrollToEnd();
                    return;
                }
                var args=new List<string>{path};
                if(mode==Mode.Create){
                    string name=Box("ProjectName").Text.Trim();
                    if(name.Length==0) throw new InvalidOperationException("请填写一个项目名称。");
                    args.Add("--name="+name);
                    string goal=Box("Goal").Text.Trim();
                    if(goal.Length!=0) args.Add("--goal="+goal);
                    if(Toggle("Capture").IsChecked==true) args.Add("--auto-memory");
                } else {
                    args.Add("--upgrade");
                    if(Toggle("Backup").IsChecked==true){
                        backup=Box("BackupPath").Text;
                        if(String.IsNullOrWhiteSpace(backup)) throw new InvalidOperationException("请选择有效的备份位置。");
                        args.Add("--backup-to="+backup);
                    }
                }
                Lock(true,mode==Mode.Create?"正在创建…":"正在升级…");
                string result=await Task.Run(()=>Engine.Run(args.ToArray()));
                // A completed project's private goal and capture consent belong to that project only.
                if (mode==Mode.Create) {
                    Toggle("Capture").IsChecked=false;
                    Box("Goal").Text="";
                    autoPath=true;
                    Box("ProjectName").Text="我的项目";
                    SetPath(DefaultPath());
                    UpdatePrivacy();
                }
                completed=true;
                Show("Fields",false);
                Show("Result",true);
                paths[1]=paths[2]=path;
                Label("Heading",mode==Mode.Create ? "工作区已创建" : "工作区已升级");
                Label("Intro",mode==Mode.Create ? "项目已就绪。你可以现在打开，也可以稍后在 Codex 中添加下方目录。" :
                      "工作区校验通过。请在 Codex 中重新打开，核对配置和项目进度。");
                Label("ResultTitle","工作区位置");
                Box("FinalPath").Text=path;
                Btn("CopyPath").Content="复制工作区路径";
                Label("ResultNote",backup==null ? "" : "已保存本地备份  "+backup);
                Show("ResultNote",backup!=null);
                bool hooks=mode==Mode.Create ? args.Contains("--auto-memory") :
                    result.IndexOf("\n已生成项目 Hooks。", StringComparison.Ordinal)>=0;
                Label("Report",hooks ?
                    "项目 Hooks 已配置。如需审阅，首次提问后会提示如何在 Codex 中确认信任。" :
                    "当前使用摘要模式，不自动保存对话原文。");
                Show("Findings",true);
                Find<ScrollViewer>("ContentScroll").ScrollToTop();
                if (launchAfterCreate) await RequestOpen();
            } catch(Exception e) {
                string note=backup!=null && File.Exists(backup)?"\n指定的备份位置已有文件，请核对并保留。":"";
                Error(e.Message+note);
            } finally { Lock(false,""); }
        }
    }
    public static class Program
    {
        [STAThread]
        public static int Main()
        {
            try {
                return new Application().Run(new SetupWindow());
            } catch(Exception e) {
                MessageBox.Show(e.GetBaseException().Message,"Continuo",MessageBoxButton.OK,MessageBoxImage.Error);
                return 1;
            }
        }
    }
}
