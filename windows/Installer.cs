using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace Continuo
{
    internal sealed class InstallWindow : ShellWindow
    {
        readonly Func<string,bool,string> deploy;
        readonly Action<string> start;
        readonly bool updating;
        string installed;

        public InstallWindow() : this(Deployment.DefaultRoot, Deployment.InstalledRoot != null, Deployment.Install,
            exe => {
                using (var app = Process.Start(new ProcessStartInfo(exe) {
                    UseShellExecute = false, WorkingDirectory = Path.GetDirectoryName(exe)
                })) if (app == null) throw new IOException("打开失败，请直接运行上方的主程序。");
            }) { }

        internal InstallWindow(string startPath, bool updating, Func<string,bool,string> install, Action<string> run)
            : base("Installer", 806, 559)
        {
            deploy = install;
            start = run;
            this.updating = updating;
            Title = "Continuo 安装程序";
            Visible(SettingsButton, false);
            F<TextBlock>("TopNote").Text = "Windows x64    ·    v" + Theme.Version;
            F<Grid>("Hero").Height = 172;
            F<TextBlock>("HeroTitle").FontSize = 27;
            Hero(null, updating ? "更新 Continuo" : "安装 Continuo",
                 updating ? "请先关闭已打开的 Continuo 窗口。" : null, null, null);
            var input = B<TextBox>("InstallPath");
            input.TextChanged += (s,e) => {
                Notice("");
                string path = input.Text.Trim().TrimEnd('\\','/');
                B<TextBlock>("DefaultProjects").Text = updating ?
                    "更新会保留项目和目录设置。" :
                    String.IsNullOrEmpty(path) ? "请选择安装目录。" : "默认项目目录　" + path + @"\Projects";
            };
            input.Text = startPath;
            if (updating) {
                B<TextBlock>("InstallText").Text = "更新";
                B<TextBlock>("ShortcutLabel").Text = "补建桌面快捷方式";
                B<CheckBox>("Shortcut").IsChecked = false;
                input.IsReadOnly = true;
                Visible(B<Button>("Browse"), false);
            }
            B<Button>("Browse").Click += (s,e) => {
                try {
                    string chosen = Theme.Pick(this, input.Text.Trim(), "选择 Continuo 的安装目录", true);
                    if (chosen != null) input.Text = chosen;
                } catch (Exception ex) { Notice(ex.Message, true); }
            };
            B<Button>("Install").Click += async (s,e) => await Submit();
        }

        // IShellLink needs an apartment. Keep its lifetime and all disk access off the UI thread.
        internal async Task Submit()
        {
            if (Busy) return;
            if (installed != null) {
                try { start(installed); Close(); }
                catch (Exception ex) { Notice("无法打开 Continuo。" + ex.Message, true); }
                return;
            }
            string location = B<TextBox>("InstallPath").Text.Trim();
            bool link = B<CheckBox>("Shortcut").IsChecked == true;
            var progress = B<ProgressBar>("Progress");
            Lock(true);
            try {
                B<TextBlock>("InstallText").Text = updating ? "正在更新…" : "正在安装…";
                Visible(progress, true);
                progress.IsIndeterminate = true;
                var done = new TaskCompletionSource<string>();
                var thread = new Thread(() => {
                    try { done.SetResult(deploy(location,link)); }
                    catch (Exception ex) { done.SetException(ex); }
                });
                thread.SetApartmentState(ApartmentState.STA);
                thread.Start();
                installed = await done.Task;
                Visible(B<StackPanel>("Choices"), false);
                Visible(B<StackPanel>("Ready"), true);
                F<Grid>("Hero").Height = 224;
                Hero(null, updating ? "更新完成" : "安装完成", null, null, null);
                B<TextBox>("Executable").Text = installed;
                B<TextBlock>("InstallText").Text = "打开 Continuo";
                Reflow();
            } catch (Exception ex) {
                B<TextBlock>("InstallText").Text = updating ? "更新" : "安装";
                Notice(ex.Message, true);
            } finally {
                progress.IsIndeterminate = false;
                Visible(progress, false);
                Lock(false);
            }
        }
    }

    public static class Installer
    {
        [STAThread]
        public static int Main()
        {
            try { return new Application().Run(new InstallWindow()); }
            catch (Exception ex) {
                MessageBox.Show(ex.GetBaseException().Message, "Continuo 安装程序", MessageBoxButton.OK, MessageBoxImage.Error);
                return 1;
            }
        }
    }
}
