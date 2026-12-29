using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Media;

namespace Continuo
{
    internal sealed class ProjectRow
    {
        public ProjectEntry Entry { get; private set; }
        public string Name { get { return Entry.Name; } }
        public string Folder { get { return Entry.Folder; } }
        public string ShortPath { get { return DisplayPath(Folder, 64); } }
        public string Icon { get { return Entry.Available ? "\uE8B7" : "\uE7BA"; } }
        public Brush Tone { get; private set; }
        public Brush Tint { get; private set; }
        public string Date { get { return Entry.Available ? When(Entry.LastOpened) : "重新定位"; } }

        internal ProjectRow(ProjectEntry item)
        {
            Entry = item;
            int tone = 0;
            foreach (char c in item.Folder) tone = (tone * 31 + c) % 5;
            var color = (SolidColorBrush)Theme.ColorOf(
                new [] { "#257C6A", "#A46732", "#516DB3", "#6851C5", "#9A5281" }[tone],
                new [] { "#7AD5BF", "#E2AD79", "#91A9F1", "#B5A5FD", "#ED9BCA" }[tone]);
            Tone = color;
            Tint = new SolidColorBrush(color.Color) { Opacity = 0.12 };
        }

        internal static string When(DateTime date)
        {
            if (date.Date == DateTime.Today) return "今天 " + date.ToString("HH:mm");
            if (date.Date == DateTime.Today.AddDays(-1)) return "昨天 " + date.ToString("HH:mm");
            return date.ToString(date.Year == DateTime.Now.Year ? "M 月 d 日" : "yyyy 年 M 月 d 日");
        }

        internal static string DisplayPath(string path, int length)
        {
            if (path.Length <= length) return path;
            int first = path.IndexOf('\\', path.Length - length + 5);
            return Path.GetPathRoot(path) + "…" + (first >= 0 ? path.Substring(first) : "\\" + Path.GetFileName(path));
        }
    }

    internal sealed class HomeWindow : ShellWindow
    {
        readonly string projectsRoot, settings, hideStep;
        readonly Projects projects;
        readonly Action<string> activate;
        ProjectEntry recent, archiveProject;
        bool inDetails;
        Task opening;
        string openingPath;

        public HomeWindow() : this(WorkspaceLocations.SettingsDirectory(),
            Path.Combine(Directory.GetParent(Path.GetDirectoryName(typeof(HomeWindow).Assembly.Location)).FullName, "Projects"),
            CodexDesktop.Open) { }

        static int LaunchHeight(string settings)
        {
            if (settings == null) return 526;
            var index = new FileInfo(Path.Combine(settings, "recent-projects.txt"));
            try { return index.Exists && index.Length > 0 ? 698 : 526; }
            catch (IOException) { return 526; }
            catch (UnauthorizedAccessException) { return 526; }
        }

        internal HomeWindow(string settings, string projectsRoot, Action<string> activate) : base("Home", 946, LaunchHeight(settings))
        {
            this.projectsRoot = projectsRoot;
            this.settings = settings;
            this.activate = activate;
            hideStep = settings == null ? null : Path.Combine(settings, "hide-step.txt");
            projects = new Projects(settings);
            Title = "Continuo";
            RefreshShelf(new List<ProjectEntry>());
            ContentRendered += async (s,e) => await Reload();
            ActionButton.Click += async (s,e) => {
                if (recent == null) await Manage("create", null);
                else await Open(recent);
            };
            MoreButton.Click += (s,e) => Menu(MoreButton, recent);
            SettingsButton.Click += async (s,e) => {
                if (inDetails) await Back();
                else ShowSettings();
            };
            B<Button>("Existing").Click += async (s,e) => await AddProject(null);
            B<Button>("NewProject").Click += async (s,e) => await Manage("create", null);
            B<StackPanel>("Rows").AddHandler(Button.ClickEvent, new RoutedEventHandler(RowClicked));
            B<RadioButton>("Fixed").Checked += (s,e) => B<DockPanel>("PinOptions").IsEnabled = true;
            B<RadioButton>("Fixed").Unchecked += (s,e) => B<DockPanel>("PinOptions").IsEnabled = false;
            B<Button>("PickFixed").Click += (s,e) => {
                try {
                    var path = B<TextBox>("FixedPath");
                    string chosen = Theme.Pick(this, path.Text, "选择存放项目的父目录", true);
                    if (chosen != null) path.Text = chosen;
                } catch (Exception ex) { Notice(ex.Message, true); }
            };
            B<Button>("Save").Click += async (s,e) => await SaveSettings();
            B<Button>("RecheckArchive").Click += async (s,e) => await ShowArchive(archiveProject);
            PreviewKeyDown += async (s,e) => {
                if (Busy) return;
                if (inDetails && e.Key == Key.Escape) { e.Handled = true; await Back(); }
                else if (!inDetails && Keyboard.Modifiers == ModifierKeys.Control) {
                    if (e.Key == Key.N) { e.Handled = true; await Manage("create", null); }
                    else if (e.Key == Key.O) { e.Handled = true; await AddProject(null); }
                }
            };
        }

        internal void RefreshShelf(List<ProjectEntry> entries)
        {
            recent = entries.Count > 0 ? entries[0] : null;
            bool welcome = recent == null;
            if (welcome) {
                Hero(null, "从一个项目开始", "在同一项目里，换个对话也能接着做。", "新建项目", null);
            } else {
                if (entries.Count > 1 && Height == 526 && WindowState == WindowState.Normal)
                    Height = Math.Min(SystemParameters.WorkArea.Height, 698);
                string note = recent.Next.Length == 0 || File.Exists(hideStep) ? ProjectRow.DisplayPath(recent.Folder, 38) : "下一步 · " + recent.Next;
                Hero("上次打开   ·   " + ProjectRow.When(recent.LastOpened), recent.Name,
                     recent.Available ? note : "工作区暂不可用，请重新定位。 " + recent.Folder,
                     recent.Available ? "在 Codex 中继续" : "重新定位", "\uE81C");
            }
            F<TextBlock>("HeroCommandIcon").Text = welcome ? "\uE710" : recent.Available ? "\uE8A7" : "\uE8E5";
            F<TextBlock>("Subtitle").ToolTip = welcome ? null : recent.Folder;
            Visible(MoreButton, !welcome);
            B<TextBlock>("SectionTitle").Text = welcome ? "已有项目" : "其他项目";
            Visible(B<TextBlock>("SectionTitle"), entries.Count != 1);
            Visible(B<TextBlock>("WelcomeHint"), welcome);
            Visible(B<Button>("NewProject"), !welcome);
            B<Button>("Existing").Style = (Style)Frame.FindResource(welcome ? (object)typeof(Button) : "Link");
            var rows = B<StackPanel>("Rows");
            var template = (DataTemplate)Body.Resources["ProjectRow"];
            rows.Children.Clear();
            for (int i=1; i<entries.Count; i++) {
                var row = (Grid)template.LoadContent();
                row.DataContext = new ProjectRow(entries[i]);
                rows.Children.Add(row);
            }
            Reflow();
        }

        // Read the index and the bounded project headers off the UI thread.
        internal async Task Reload(string remember = null, string forget = null)
        {
            Lock(true);
            try {
                var list = await Task.Run(() => {
                    if (remember != null) projects.Remember(remember);
                    if (forget != null && !String.Equals(remember, forget, StringComparison.OrdinalIgnoreCase))
                        projects.Forget(forget);
                    return projects.Load();
                });
                RefreshShelf(list);
            } catch (Exception ex) { Notice("项目列表未更新。" + ex.Message, true); }
            finally { Lock(false); }
        }

        async void RowClicked(object sender, RoutedEventArgs args)
        {
            var button = args.OriginalSource as Button;
            var row = button == null ? null : button.DataContext as ProjectRow;
            if (row == null || Busy) return;
            if ((string)button.Tag == "menu") Menu(button, row.Entry);
            else await Open(row.Entry);
        }

        async Task AddProject(ProjectEntry lost)
        {
            try {
                string folder = Theme.Pick(this, lost == null ? projectsRoot : lost.Folder,
                    "选择已有的 Continuo 工作区（包含 PROJECT.md）", false);
                if (folder == null) return;
                new WorkspaceLocations(settings, projectsRoot).CheckTarget(folder);
                await Reload(folder, lost == null ? null : lost.Folder);
            } catch (Exception ex) { Notice(ex.Message,true); }
        }

        async Task Manage(string action, string path)
        {
            if (Busy) return;
            try {
                Notice("");
                var editor = new SetupWindow(action, path, projectsRoot) {
                    Owner = this, WindowStartupLocation = WindowStartupLocation.CenterOwner, ShowInTaskbar = false
                };
                editor.ShowDialog();
                if (editor.CompletedPath != null) await Reload(editor.CompletedPath);
            } catch (Exception ex) { Notice(ex.GetBaseException().Message, true); }
        }

        internal async Task Open(ProjectEntry item)
        {
            if (Busy) return;
            if (!item.Available) { await AddProject(item); return; }
            bool lost = false;
            Lock(true);
            try {
                if (opening == null || opening.IsCompleted || openingPath != item.Folder) {
                    openingPath = item.Folder;
                    opening = Task.Run(() => activate(item.Folder));
                }
                if (await Task.WhenAny(opening, Task.Delay(8000)) != opening) {
                    Notice("Codex 暂未响应。请从项目菜单复制路径，手动添加工作区。", true);
                    return;
                }
                await opening;
                await Reload(item.Folder);
            } catch (DirectoryNotFoundException) {
                lost = true;
            } catch (FileNotFoundException) {
                Notice("未找到 Codex 桌面应用。项目已保留，安装 Codex 后再试。", true);
            } catch (Exception ex) { Notice("未能启动 Codex。可在项目菜单中复制路径。 " + ex.Message, true); }
            finally { Lock(false); }
            if (lost) {
                await Reload();
                Notice("没有找到原来的工作区，请重新定位。", true);
            }
        }

        void Menu(Button anchor, ProjectEntry item)
        {
            if (item == null || Busy) return;
            var menu = new ContextMenu {
                PlacementTarget = anchor, Placement = PlacementMode.Bottom,
                Background = (Brush)Frame.Resources["Paper"], Foreground = (Brush)Frame.Resources["Ink"],
                BorderBrush = (Brush)Frame.Resources["Line"], MinWidth = 186, Padding = new Thickness(5)
            };
            Action<string,string,Func<Task>> add = (label, icon, action) => {
                var option = new MenuItem {
                    Header = label, Icon = new TextBlock { Text=icon, Style=(Style)Frame.Resources["Icon"] },
                    Padding = new Thickness(9,7,17,7)
                };
                option.Click += async (s,e) => {
                    try { await action(); }
                    catch (Exception ex) { Notice(ex.Message, true); }
                };
                menu.Items.Add(option);
            };
            if (item.Available) {
                add("在 Codex 中打开", "\uE8A7", () => Open(item));
                add("打开文件夹", "\uE8E5", () => {
                    if (!Directory.Exists(item.Folder)) throw new DirectoryNotFoundException("工作区已移动，请重新打开。");
                    using (Process.Start(new ProcessStartInfo(item.Folder) { UseShellExecute=true, Verb="open" })) { }
                    return Task.CompletedTask;
                });
                add("留档设置", "\uE8F1", () => ShowArchive(item));
                add("检查工作区", "\uE9D9", () => Manage("check", item.Folder));
                add("升级工作区", "\uE74A", () => Manage("upgrade", item.Folder));
            } else add("重新定位", "\uE8B7", () => AddProject(item));
            add("复制项目路径", "\uE8C8", () => {
                Clipboard.SetText(item.Folder);
                Notice("已复制项目路径。");
                return Task.CompletedTask;
            });
            menu.Items.Add(new Separator());
            add("从列表移除", "\uE738", () => Reload(null, item.Folder));
            menu.IsOpen = true;
        }

        void ShowPage(string page)
        {
            inDetails = page != "Shelf";
            Visible(F<Grid>("Hero"), !inDetails);
            foreach (string name in new[] { "Shelf", "Preferences", "Archive" })
                Visible(B<StackPanel>(name), name == page);
            F<TextBlock>("SettingsText").Text = inDetails ? "返回" : "设置";
            F<TextBlock>("SettingsIcon").Text = inDetails ? "\uE72B" : "\uE713";
            System.Windows.Automation.AutomationProperties.SetName(SettingsButton, F<TextBlock>("SettingsText").Text);
            Reflow();
            Notice("");
        }

        async Task ShowArchive(ProjectEntry item)
        {
            if (Busy || item == null) return;
            archiveProject = item;
            var title = B<TextBlock>("ArchiveState");
            var detail = B<TextBlock>("ArchiveDetail");
            var steps = B<StackPanel>("ArchiveSteps");
            B<TextBlock>("ArchiveName").Text = item.Name;
            var path = B<TextBlock>("ArchivePath");
            path.Text = ProjectRow.DisplayPath(item.Folder, 68);
            path.ToolTip = item.Folder;
            title.Text = "正在检查留档状态…";
            detail.Text = "";
            Visible(steps, false);
            ShowPage("Archive");
            Lock(true);
            try {
                var status = await Task.Run(() => Engine.CheckArchive(item.Folder));
                detail.Text = status.Message;
                switch (status.Code) {
                    case "configured":
                        title.Text = "已配置关键对话留档";
                        detail.Text = "尚未收到钩子事件。当前启用状态请在 Codex 中确认。";
                        break;
                    case "triggered":
                        title.Text = "已收到钩子事件";
                        detail.Text = "尚未核实问答入库。当前启用状态请在 Codex 中确认。";
                        break;
                    case "verified":
                        title.Text = "已核实留档记录";
                        break;
                    case "stale":
                    case "failed":
                        title.Text = "请核对留档状态";
                        break;
                    case "off":
                        title.Text = "摘要模式";
                        detail.Text = "如需保留关键问答原文，可在项目对话中请助理配置留档。";
                        return;
                    case "paused":
                        title.Text = "留档已暂停";
                        detail.Text = "如需恢复，请在项目对话中告诉助理。";
                        return;
                    default:
                        title.Text = "需要检查工作区";
                        return;
                }
                Visible(steps, true);
            } catch (Exception ex) {
                title.Text = "暂时无法读取留档状态";
                detail.Text = ex.Message;
            } finally {
                Lock(false);
                Reflow();
            }
        }

        void ShowSettings()
        {
            try {
                var locations = new WorkspaceLocations(settings, projectsRoot);
                B<TextBlock>("DefaultPath").Text = projectsRoot;
                B<RadioButton>(locations.Policy == "fixed" ? "Fixed" : locations.Policy == "last" ? "Last" : "Default").IsChecked = true;
                B<DockPanel>("PinOptions").IsEnabled = locations.Policy == "fixed";
                B<TextBox>("FixedPath").Text = locations.DefaultUnavailable ? "" : locations.Parent;
                B<CheckBox>("ShowStep").IsChecked = !File.Exists(hideStep);
                B<TextBlock>("Version").Text = "Continuo  " + Theme.Version + "   ·   Windows x64";
                ShowPage("Preferences");
                if (locations.DefaultUnavailable) Notice("固定位置暂时不可用，请检查目录或选择新的位置。", true);
            } catch (Exception ex) { Notice(ex.Message, true); }
        }

        async Task Back()
        {
            archiveProject = null;
            ShowPage("Shelf");
            await Reload();
        }

        async Task SaveSettings()
        {
            try {
                var locations = new WorkspaceLocations(settings, projectsRoot);
                if (B<RadioButton>("Fixed").IsChecked == true) locations.SetDefault(B<TextBox>("FixedPath").Text.Trim());
                else if (B<RadioButton>("Last").IsChecked == true) locations.FollowLast();
                else locations.UseDefault();
                if (B<CheckBox>("ShowStep").IsChecked == true) {
                    if (File.Exists(hideStep)) File.Delete(hideStep);
                } else if (!File.Exists(hideStep)) {
                    using (File.Open(hideStep, FileMode.CreateNew, FileAccess.Write, FileShare.None)) { }
                }
                await Back();
            } catch (Exception ex) { Notice("未能完整保存设置。" + ex.Message,true); }
        }
    }

    public static class Program
    {
        [STAThread]
        public static int Main(string[] args)
        {
            try {
                if (Deployment.HandleArguments(args)) return 0;
                return new Application().Run(new HomeWindow());
            } catch (Exception ex) {
                MessageBox.Show(ex.GetBaseException().Message, "Continuo", MessageBoxButton.OK, MessageBoxImage.Error);
                return 1;
            }
        }
    }
}
