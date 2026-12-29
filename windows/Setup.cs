using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Continuo
{
    public sealed class SetupWindow : Window
    {
        enum Mode { Create, Upgrade, Check }
        static readonly string[] Titles = { "新建项目", "升级工作区", "检查工作区" };
        static readonly string[] Intro = {
            "",
            "保留项目资料、任务、记忆和留档设置。请先等所有会话完成写入和问答配对。",
            "只读检查本地工作区的安装文件、记忆库和 Hooks 状态。不会显示对话正文。"
        };
        readonly Grid form;
        readonly WorkspaceLocations locations;
        readonly Func<string,string> chooseParent;
        readonly Mode mode;
        bool busy, ready, autoPath;
        public string CompletedPath { get; private set; }
        string backupOverride;
        readonly Action<string> openProject;
        Task<string> pendingOpen;

        public SetupWindow() : this(CodexDesktop.Open) { }

        public SetupWindow(Action<string> openProject)
            : this(openProject, WorkspaceLocations.SettingsDirectory(), null) { }

        public SetupWindow(Action<string> openProject, string settingsDirectory, Func<string,string> chooseParent)
            : this(openProject, settingsDirectory, chooseParent, "create", null, null) { }

        public SetupWindow(string action, string path, string projectsRoot)
            : this(CodexDesktop.Open, WorkspaceLocations.SettingsDirectory(), null, action, path, projectsRoot) { }

        public SetupWindow(Action<string> openProject, string settingsDirectory, Func<string,string> chooseParent,
                           string action, string path, string projectsRoot)
        {
            switch (action) {
                case "create": mode = Mode.Create; break;
                case "check": mode = Mode.Check; break;
                case "upgrade": mode = Mode.Upgrade; break;
                default: throw new ArgumentException("未知的工作区操作。", "action");
            }
            if (openProject == null) throw new ArgumentNullException("openProject");
            this.openProject = openProject;
            locations = new WorkspaceLocations(settingsDirectory, projectsRoot);
            this.chooseParent = chooseParent ?? (initial => Theme.Pick(this, initial,
                "选择存放新工作区的父目录。每个项目会在此目录下新建自己的文件夹。", true));
            Title = "Continuo   ·   " + Titles[(int)mode];
            Width = Math.Min(926, SystemParameters.WorkArea.Width);
            Height = Math.Min(633, SystemParameters.WorkArea.Height);
            MinWidth = Math.Min(520, Width);
            MinHeight = Math.Min(440, Height);
            WindowStartupLocation = WindowStartupLocation.CenterOwner;
            form = Theme.Read("Setup");
            Theme.Apply(form);
            Background = (Brush)form.Resources["Paper"];
            Find<Image>("Brand").Source = Theme.Artwork("Brand");
            Content = form;
            Label("Heading", Titles[(int)mode]);
            Label("Intro", Intro[(int)mode]);
            Show("Intro", mode != Mode.Create);
            autoPath = mode == Mode.Create;
            Show("NewName",autoPath);
            Show("NewOptions",autoPath);
            Show("UpgradeOptions",mode == Mode.Upgrade);
            Show("DefaultControls",autoPath);
            Show("PathMode",autoPath);
            Box("ProjectName").Text = "我的项目";
            Box("ParentFolder").Text = locations.Parent;
            Box("Location").Text = path ?? "";
            UpdateLocationControls();
            UpdatePrivacy();
            if (mode == Mode.Upgrade) UpdateBackup();
            Actions();

            Btn("Back").Click += (s,e) => Close();
            Find<Expander>("Advanced").Expanded += (s,e) => Find<ScrollViewer>("ContentScroll").ScrollToEnd();
            Box("Location").TextChanged += (s,e) => {
                if (mode == Mode.Upgrade) {
                    backupOverride = null;
                    Toggle("Backup").IsChecked=true;
                    UpdateBackup();
                }
                Show("Findings", false);
                if (mode == Mode.Check) Actions();
                if (ready) Show("ErrorBox", false);
            };
            Box("ProjectName").TextChanged += (s,e) => PreviewPath();
            Box("ParentFolder").TextChanged += (s,e) => PreviewPath();
            Btn("PathMode").Click += (s,e) => {
                autoPath = !autoPath;
                UpdateLocationControls();
                Box(autoPath ? "ParentFolder" : "Location").Focus();
            };
            Btn("Browse").Click += (s,e) => Browse();
            Btn("SetDefault").Click += (s,e) => ChangeDefault(false);
            Btn("FollowLast").Click += (s,e) => ChangeDefault(true);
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
            ContentRendered += async (s,e) => {
                if (!ready && !busy) await Probe();
                if (ready && mode == Mode.Create) {
                    Box("ProjectName").Focus();
                    Box("ProjectName").SelectAll();
                }
            };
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
            Btn("Back").IsEnabled = Btn("Cancel").IsEnabled = !busy;
            Btn("Primary").IsEnabled = !busy;
            if (busy) { Btn("Primary").Content = status; Show("ErrorBox",false); }
            else Actions();
        }
        void Actions()
        {
            if (busy) return;
            bool checkedWorkspace = mode == Mode.Check && Find<Border>("Findings").Visibility == Visibility.Visible;
            string action = mode == Mode.Create ? "创建项目" :
                            mode == Mode.Check ? (checkedWorkspace ? "重新检查" : "开始检查") :
                            Toggle("Backup").IsChecked == true ? "备份并升级" : "升级工作区";
            bool completed = CompletedPath != null;
            Btn("Cancel").Content = completed || checkedWorkspace ? "完成" : "取消";
            Btn("Primary").Content = !ready ? "重新检测" : completed ? "在 Codex 中打开" : action;
            Label("Footer", !completed && mode == Mode.Upgrade ? "如发现程序文件被修改，将停止升级。" : "");
        }

        static bool ValidFolderName(string name)
        {
            return name.Length > 0 && name.Length <= 80 && !name.EndsWith(".") &&
                name.IndexOfAny(Path.GetInvalidFileNameChars()) < 0;
        }

        // The path shown beneath the parent is exactly the one passed to the engine.
        // Explicit path mode keeps the destination independent of the project name.
        void PreviewPath()
        {
            if (ready) Show("ErrorBox",false);
            if (!autoPath) return;
            string parent = Box("ParentFolder").Text.Trim();
            string name = Box("ProjectName").Text.Trim();
            string result = "";
            if (ValidFolderName(name) && Engine.LocalDrivePath(parent)) {
                try { result = Path.Combine(parent, name); }
                catch (ArgumentException) { }
            }
            Box("Location").Text = result;
            Label("LocationNote", result.Length != 0 ? "项目目录　" + result :
                !ValidFolderName(name) ? "请输入可用作文件夹名的项目名称。" : "请选择本机上的存放位置。");
        }

        void UpdateLocationControls()
        {
            Show("ParentFolder",autoPath);
            Show("Location",!autoPath);
            Show("MissingDefault",mode == Mode.Create && locations.DefaultUnavailable);
            if (mode != Mode.Create) {
                Label("LocationLabel","已有工作区");
                Label("LocationNote","请选择包含 PROJECT.md 和 .project-assistant.json 的工作区根目录。");
                return;
            }
            Label("LocationLabel", autoPath ? "存放位置" : "完整项目目录");
            Btn("PathMode").Content = autoPath ? "指定完整路径" : "按项目名称生成";
            Show("FollowLast", locations.HasDefault);
            Btn("SetDefault").Content = locations.HasDefault ? "更改默认目录" : "设置默认目录";
            Btn("SetDefault").ToolTip = "选择存放新项目的父目录，项目名会自动追加。";
            if (autoPath) PreviewPath();
            else Label("LocationNote","请选择一个新目录或空文件夹。修改名称不会改变此路径。");
        }
        void ChangeDefault(bool followLast)
        {
            if (busy || mode != Mode.Create) return;
            try {
                if (followLast) locations.FollowLast();
                else {
                    string selected = chooseParent(locations.Parent);
                    if (String.IsNullOrEmpty(selected)) return;
                    locations.SetDefault(selected);
                }
                autoPath = true;
                Box("ParentFolder").Text=locations.Parent;
                UpdateLocationControls();
                if (ready) Show("ErrorBox",false);
            } catch (Exception e) { Error("未能更改默认目录。" + e.Message); }
        }
        void UpdatePrivacy()
        {
            bool capture = Toggle("Capture").IsChecked == true;
            Find<Expander>("Advanced").Header = capture ? "项目目标与对话留档 · 已选留档" : "项目目标与对话留档";
            Label("Privacy", capture ?
                "Windows 会临时保护输入，选中的问答以明文保存在工作区。请在 Codex 中审阅并启用你信任的 Hooks。" :
                "默认只整理任务和记忆摘要。开启后，Windows 会临时保护输入，选中的问答以明文保存在工作区。");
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
                if (autoPath) {
                    string folder = chooseParent(Box("ParentFolder").Text);
                    if (!String.IsNullOrEmpty(folder)) Box("ParentFolder").Text = folder;
                    return;
                }
                string selected = Theme.Pick(this, Box("Location").Text,
                    mode==Mode.Create ? "选择新工作区的空文件夹" : "选择已有的工作区根目录", mode==Mode.Create);
                if (selected != null) Box("Location").Text = selected;
            } catch (Exception e) { Error(e.Message); }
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
                Show("Runtime", false);
                ready=true;
            } catch (Exception e) {
                ready=false;
                Show("Runtime",true);
                Label("Runtime","内置环境未就绪");
                Error(e.Message);
            } finally { Lock(false,""); }
        }
        string LaunchStatus(string folder)
        {
            try {
                openProject(folder);
                return "已请求 Codex 打开项目。";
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
            Show("Intro",true);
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
            if (CompletedPath != null) {
                try { await RequestOpen(); }
                finally { Lock(false,""); }
                return;
            }
            Show("ErrorBox",false);
            Show("Findings",false);
            string backup=null;
            try {
                string name = Box("ProjectName").Text.Trim();
                if (mode == Mode.Create && name.Length == 0) throw new InvalidOperationException("请填写项目名称。");
                if (autoPath && !ValidFolderName(name))
                    throw new InvalidOperationException("项目名称无法作为文件夹名。请更改名称或指定完整路径。");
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
                    locations.CheckTarget(path);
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
                string note = backup == null ? "" : "已保存本地备份  " + backup;
                if (mode==Mode.Create) {
                    try { locations.Created(path); }
                    catch (Exception) { note = "工作区已创建，但未能记住本次使用的父目录。"; }
                    // A completed project's private goal and capture consent belong to that project only.
                    Toggle("Capture").IsChecked=false;
                    Box("Goal").Text="";
                    UpdatePrivacy();
                }
                CompletedPath=path;
                Show("Fields",false);
                Show("Result",true);
                Label("Heading",mode==Mode.Create ? "工作区已创建" : "工作区已升级");
                Label("Intro",mode==Mode.Create ? "" : "请在 Codex 中重新打开工作区。");
                Label("ResultTitle","工作区位置");
                Box("FinalPath").Text=path;
                Btn("CopyPath").Content="复制工作区路径";
                Label("ResultNote",note);
                Show("ResultNote",note.Length!=0);
                bool hooks=mode==Mode.Create ? args.Contains("--auto-memory") :
                    result.IndexOf("\n已生成项目 Hooks。", StringComparison.Ordinal)>=0;
                Label("Report",hooks ?
                    "已配置关键对话留档。请在 Codex 的「设置 → Hooks」审阅四条命令，只启用你信任的命令，再在同一工作区新开对话。" :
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
}
