// Open a verified workspace through the registered Windows desktop app.
// No user settings, Codex state, PATH search, shell command or trust flags.
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;

namespace Continuo
{
    internal static class CodexDesktop
    {
        internal const string Family = "OpenAI.Codex_2p2nqsd0c76g0";
        const string ApplicationId = Family + "!App";

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
        static extern int GetPackagesByPackageFamily(string family, ref uint count,
            IntPtr names, ref uint length, IntPtr buffer);

        [ComImport, Guid("45BA127D-10A8-46EA-8AB7-56EA9078943C")]
        class ActivationManager { }

        [ComImport, Guid("2E941141-7F97-4756-BA1D-9DECDE894A3D"),
         InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IApplicationActivationManager
        {
            void ActivateApplication([MarshalAs(UnmanagedType.LPWStr)] string id,
                [MarshalAs(UnmanagedType.LPWStr)] string arguments, uint options, out uint pid);
        }

        internal static bool Installed()
        {
            uint count = 0, length = 0;
            int status = GetPackagesByPackageFamily(Family, ref count, IntPtr.Zero, ref length, IntPtr.Zero);
            // The size query returns ERROR_INSUFFICIENT_BUFFER for registered packages.
            if (status != 0 && status != 122) throw new Win32Exception(status);
            return count != 0;
        }

        internal static string ExecutionAlias()
        {
            // The package-specific app execution alias launches the desktop application.
            // The similarly named codex.exe may instead be a console client.
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (String.IsNullOrEmpty(local)) return null;
            var alias = new FileInfo(Path.Combine(local, "Microsoft", "WindowsApps", Family, "chatgpt-desktop.exe"));
            return alias.Exists && alias.Length == 0 && (alias.Attributes & FileAttributes.ReparsePoint) != 0
                ? alias.FullName : null;
        }

        internal static string Arguments(string workspace)
        {
            if (!Engine.LocalDrivePath(workspace)) throw new DirectoryNotFoundException();
            string folder = Path.GetFullPath(workspace).TrimEnd('\\');
            if (folder.Length < 4 || !Directory.Exists(folder) ||
                !File.Exists(Path.Combine(folder, ".project-assistant.json")) ||
                !File.Exists(Path.Combine(folder, "PROJECT.md")))
                throw new DirectoryNotFoundException();
            for (var dir = new DirectoryInfo(folder); dir != null; dir = dir.Parent)
                if ((dir.Attributes & FileAttributes.ReparsePoint) != 0)
                    throw new DirectoryNotFoundException();
            return "--open-project " + Engine.Quote(folder);
        }

        static ProcessStartInfo StartInfo(string alias, string arguments)
        {
            return new ProcessStartInfo(alias, arguments)
            {
                UseShellExecute = false,
                WorkingDirectory = Environment.SystemDirectory
            };
        }

        internal static void Open(string workspace)
        {
            Dispatch(workspace, Installed(), ExecutionAlias(), Activate);
        }

        internal static void Dispatch(string workspace, bool installed, string alias, Action<string,string> activate)
        {
            string arguments = Arguments(workspace);
            if (!installed) throw new FileNotFoundException();
            if (alias != null)
            {
                try
                {
                    using (var process = Process.Start(StartInfo(alias, arguments)))
                    {
                        // A second instance can hand off the project and exit immediately.
                        if (process != null) return;
                    }
                }
                catch (Win32Exception) { /* Alias unavailable. Use package activation instead. */ }
            }
            // The application ID survives version updates and disabled execution aliases.
            activate(ApplicationId, arguments);
        }

        static void Activate(string id, string arguments)
        {
            var manager = (IApplicationActivationManager)new ActivationManager();
            try
            {
                uint pid;
                manager.ActivateApplication(id, arguments, 2 /* AO_NOERRORUI */, out pid);
            }
            finally { Marshal.ReleaseComObject(manager); }
        }
    }
}
