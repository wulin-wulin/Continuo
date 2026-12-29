using System;
using System.IO;
using System.Reflection;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Microsoft.Win32;
using Forms = System.Windows.Forms;

namespace Continuo
{
    internal static class Theme
    {
        internal static readonly bool Dark = IsDark();
        internal static readonly string Version = ((AssemblyInformationalVersionAttribute)
            Attribute.GetCustomAttribute(typeof(Theme).Assembly, typeof(AssemblyInformationalVersionAttribute))
            ?? new AssemblyInformationalVersionAttribute(typeof(Theme).Assembly.GetName().Version.ToString(3)))
            .InformationalVersion;

        static bool IsDark()
        {
            if (SystemParameters.HighContrast) return SystemColors.WindowColor.R < 128;
            try {
                return (int)Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                    "AppsUseLightTheme", 1) == 0;
            } catch (Exception) { return false; }
        }

        internal static Brush ColorOf(string light, string dark)
        {
            var brush = new SolidColorBrush((Color)ColorConverter.ConvertFromString(Dark ? dark : light));
            brush.Freeze();
            return brush;
        }

        internal static void Apply(FrameworkElement root)
        {
            ResourceDictionary r = root.Resources;
            using (var source = Resource("Checks.xaml"))
                r.MergedDictionaries.Add((ResourceDictionary)XamlReader.Load(source));
            r["Paper"] = ColorOf("#FFFFFF","#1B1B25");
            r["Ink"] = ColorOf("#201F38","#F0EDFC");
            r["Muted"] = ColorOf("#666779","#B7B6CE");
            r["Accent"] = ColorOf("#5846C2","#B6A9FF");
            r["Primary"] = ColorOf("#5D4BCC","#6752D5");
            r["Hover"] = ColorOf("#F3F2FA","#302F42");
            r["Wash"] = ColorOf("#F4F3FC","#232335");
            r["Line"] = ColorOf("#DEDFE9","#47465A");
            r["Rule"] = ColorOf("#ECEBF1","#363544");
            r["Alert"] = ColorOf("#AA3544","#FFADAF");
            if (SystemParameters.HighContrast) {
                r["Ink"] = r["Muted"] = r["Accent"] = r["Alert"] = SystemColors.WindowTextBrush;
                r["Paper"] = r["Wash"] = r["Hover"] = SystemColors.WindowBrush;
                r["Line"] = r["Rule"] = SystemColors.WindowTextBrush;
            }
        }

        sealed class PickerOwner : Forms.IWin32Window
        {
            public IntPtr Handle { get; private set; }
            public PickerOwner(Window window) { Handle = new System.Windows.Interop.WindowInteropHelper(window).Handle; }
        }

        internal static string Pick(Window owner, string start, string title, bool create)
        {
            using (var dialog = new Forms.FolderBrowserDialog {
                Description = title, ShowNewFolderButton = create
            }) {
                if (Directory.Exists(start)) dialog.SelectedPath = start;
                else if (Path.IsPathRooted(start) && Directory.Exists(Path.GetDirectoryName(start)))
                    dialog.SelectedPath = Path.GetDirectoryName(start);
                return dialog.ShowDialog(new PickerOwner(owner)) == Forms.DialogResult.OK ? dialog.SelectedPath : null;
            }
        }

        static Stream Resource(string name)
        {
            var stream = typeof(Theme).Assembly.GetManifestResourceStream(name);
            if (stream == null) throw new InvalidDataException("缺少界面资源，请重新安装 Continuo。");
            return stream;
        }

        internal static Grid Read(string name)
        {
            using (var source = Resource(name + ".xaml")) return (Grid)XamlReader.Load(source);
        }

        internal static BitmapImage Artwork(string stem)
        {
            using (var source = Resource(stem + (Dark ? "Dark" : "") + ".png")) {
                var image = new BitmapImage();
                image.BeginInit();
                image.CacheOption = BitmapCacheOption.OnLoad;
                image.StreamSource = source;
                image.EndInit();
                image.Freeze();
                return image;
            }
        }
    }

    // One visual shell for two separate executables. Never load markup from disk.
    internal class ShellWindow : Window
    {
        protected readonly Grid Frame, Body;
        protected Button ActionButton { get { return F<Button>("HeroAction"); } }
        protected Button MoreButton { get { return F<Button>("HeroMore"); } }
        protected Button SettingsButton { get { return F<Button>("Settings"); } }
        protected bool Busy;
        protected T F<T>(string name) where T : FrameworkElement { return (T)Frame.FindName(name); }
        protected T B<T>(string name) where T : FrameworkElement { return (T)Body.FindName(name); }
        protected static void Visible(UIElement control, bool show)
        {
            control.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
        }
        protected void Notice(string message, bool error = false)
        {
            F<TextBlock>("Message").Text = message;
            F<TextBlock>("Message").Foreground = (Brush)Frame.Resources[error ? "Alert" : "Ink"];
            Visible(F<Border>("Notice"), !String.IsNullOrEmpty(message));
        }
        protected void Hero(string label, string heading, string description, string action, string symbol)
        {
            Visible(F<StackPanel>("HeroLabel"), !String.IsNullOrEmpty(label));
            Visible(F<TextBlock>("Subtitle"), !String.IsNullOrEmpty(description));
            F<TextBlock>("Eyebrow").Text = label;
            F<TextBlock>("HeroTitle").Text = heading;
            F<TextBlock>("HeroTitle").ToolTip = heading;
            F<TextBlock>("Subtitle").Text = description;
            F<TextBlock>("HeroMark").Text = symbol;
            Visible(ActionButton, action != null);
            F<TextBlock>("HeroCommand").Text = action;
        }
        protected void Lock(bool value)
        {
            Busy = value;
            Frame.IsEnabled = !value;
            if (value) Notice("");
        }
        protected void Reflow()
        {
            // Navigating changes the height of several siblings in the same layout pass.
            // Recompute the scrolling extent even when the viewport size didn't change.
            for (UIElement parent = Body; parent != null; parent = VisualTreeHelper.GetParent(parent) as UIElement) {
                parent.InvalidateMeasure();
                if (parent == Frame) break;
            }
            F<ScrollViewer>("Scroll").ScrollToTop();
        }
        protected ShellWindow(string view, double width, double height)
        {
            Width = Math.Min(width, SystemParameters.WorkArea.Width);
            Height = Math.Min(height, SystemParameters.WorkArea.Height);
            MinWidth = Math.Min(664, Width);
            MinHeight = Math.Min(435, Height);
            WindowStartupLocation = WindowStartupLocation.CenterScreen;
            Frame = Theme.Read("Shell");
            Theme.Apply(Frame);
            Background = (Brush)Frame.Resources["Paper"];
            F<Image>("Brand").Source = Theme.Artwork("Brand");
            F<Image>("Harbor").Source = Theme.Artwork("Harbor");
            Visible(F<Image>("Harbor"), !SystemParameters.HighContrast);
            Body = Theme.Read(view);
            F<Border>("Pane").Child = Body;
            Content = Frame;
            F<Button>("Dismiss").Click += (s,e) => Notice("");
            Closing += (s,e) => { if (Busy) e.Cancel = true; };
        }
    }
}
