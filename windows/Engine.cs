// Windows .NET Framework installer backend. The GUI owns user consent and calls
// these synchronous entry points on a worker thread. No shell or elevated process.
using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;

namespace Continuo
{
    public static class Engine
    {
        private static readonly Encoding Utf8 = new UTF8Encoding(false);
        private const string Flags = "-I -S -X utf8 -B ";
        private const string CheckPython = @"
import sys, sqlite3, ctypes, zipfile, hashlib, json, zlib
if sys.version_info < (3, 11) or sys.maxsize <= 2**32 or not sys.flags.isolated:
    sys.exit('内置 Python 环境不兼容，请重新获取 Windows x64 安装包。')
db = sqlite3.connect(':memory:')
db.execute('select value from json_each(?)', ('[1]',)).fetchone()
db.close()
print(sys.version.split()[0])
";

        // Only the verified scripts in the private staging directory are on the
        // import path. The target supplies data only. Do not print the brief.
        private const string CheckWorkspace = @"
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd() / 'scripts'))
import doctor
root = Path(sys.argv[1]).resolve()
report = doctor.check(root, startup=True)
if report['kind'] != 'workspace': sys.exit('请选择含有有效工作区标识的 Continuo 目录。')
if sys.argv[2:] == ['hooks']:
    checks = report['checks']
    part = checks['hooks']
    problem = next((p for k, p in checks.items() if k != 'hooks' and p['severity'] in ('warn', 'error')), None)
    if (root / '.upgrading').exists():
        print('busy\t工作区正在升级，请稍后重新检查。')
    elif problem:
        print('workspace\t' + problem['text'])
    else:
        print(part['code'] + '\t' + part['text'])
    sys.exit(0)
for name, part in report['checks'].items():
    flag = {'warn': '需核对 · ', 'error': '异常 · '}.get(part['severity'], '')
    print(doctor.LABELS[name] + '　' + flag + part['text'])
";

        // Escape for the Windows C runtime argv decoder, including trailing
        // backslashes. No string ever goes through cmd.exe or PowerShell.
        internal static string Quote(string value)
        {
            if (value == null || value.IndexOf('\0') >= 0)
                throw new InvalidOperationException("安装参数无效。");
            var quoted = new StringBuilder("\"");
            int slashes = 0;
            foreach (char c in value)
            {
                if (c == '\\') { slashes++; continue; }
                bool escaped = c == '"';
                quoted.Append('\\', escaped ? slashes * 2 + 1 : slashes).Append(c);
                slashes = 0;
            }
            return quoted.Append('\\', slashes * 2).Append('"').ToString();
        }

        private static string Execute(string exe, string args, string cwd, int seconds)
        {
            var info = new ProcessStartInfo(exe, args)
            {
                WorkingDirectory = cwd,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Utf8,
                StandardErrorEncoding = Utf8
            };
            using (var process = Process.Start(info))
            {
                Task<string> output = process.StandardOutput.ReadToEndAsync();
                Task<string> errors = process.StandardError.ReadToEndAsync();
                if (!process.WaitForExit(seconds * 1000))
                {
                    try { process.Kill(); }
                    catch (InvalidOperationException) { }
                    process.WaitForExit(3000);
                    throw new InvalidOperationException("操作超时，请先检查工作区状态和备份，再尝试下一步。");
                }
                if (!Task.WaitAll(new Task[] { output, errors }, 5000))
                    throw new InvalidOperationException("无法读取完整结果，请检查工作区状态。");
                if (process.ExitCode != 0)
                {
                    string reason = errors.Result.Trim();
                    throw new InvalidOperationException(reason.Length == 0 ?
                        "命令未完成，请核对工作区路径及安装包。" : reason);
                }
                return output.Result.Trim();
            }
        }

        internal static bool LocalDrivePath(string value)
        {
            return !String.IsNullOrWhiteSpace(value) && Regex.IsMatch(value, @"^[A-Za-z]:[\\/]");
        }

        private static Stream Resource(string name)
        {
            var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
            if (stream == null) throw new InvalidOperationException("安装资源缺失，请重新获取完整安装程序。");
            return stream;
        }

        // The build pins the distribution; check both embedded byte streams before
        // executing any of their contents. Never consult PATH or the target runtime.
        private static void Extract(string stage, bool python)
        {
            string name = python ? "Python" : "Payload";
            string label = python ? "内置 Python 资源" : "安装资源";
            string folder = python ? Path.Combine(stage, "runtime") : stage;
            Directory.CreateDirectory(folder);
            using (var digest = new StreamReader(Resource(name + ".sha256"), Utf8))
            using (var data = Resource(name + ".zip"))
            using (var sha = SHA256.Create())
            {
                string expected = digest.ReadToEnd().Trim().Split(' ')[0];
                string actual = BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "");
                if (!String.Equals(expected, actual, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException(label + "校验失败，请重新获取完整安装程序。");
                data.Position = 0;
                if (python)
                {
                    // Pass the verified original ZIP to install.py, so that the Python
                    // installer can validate it again and deploy a durable local copy.
                    using (var copy = new FileStream(Path.Combine(stage, "Python.zip"), FileMode.CreateNew,
                                                      FileAccess.Write, FileShare.None))
                        data.CopyTo(copy);
                    data.Position = 0;
                }
                using (var zip = new ZipArchive(data, ZipArchiveMode.Read))
                {
                    long total = 0;
                    string pattern = python
                        ? @"\A[a-zA-Z0-9_-]+\.(?:exe|dll|_pth|pyd|zip|txt|cat)\z"
                        : @"\AProject-Assistant/(?:(?:assets|docs|scripts|templates)/)?[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*\z";
                    foreach (var file in zip.Entries)
                    {
                        if (!Regex.IsMatch(file.FullName, pattern)
                            || Regex.IsMatch(file.Name, @"^(CON|PRN|AUX|NUL|COM\d|LPT\d)(\.|$)", RegexOptions.IgnoreCase)
                            || file.Length > 16 * 1024 * 1024 || (total += file.Length) > 64 * 1024 * 1024)
                            throw new InvalidOperationException(label + "的文件名或大小异常。");
                        string path = Path.Combine(folder, file.FullName.Replace('/', '\\'));
                        Directory.CreateDirectory(Path.GetDirectoryName(path));
                        using (var target = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                        using (var source = file.Open())
                        {
                            source.CopyTo(target);
                            if (target.Length != file.Length)
                                throw new InvalidOperationException(label + "不完整。");
                        }
                    }
                }
            }
            if (python)
            {
                string[] configs = Directory.GetFiles(folder, "python*._pth");
                if (!File.Exists(Path.Combine(folder, "python.exe")) ||
                    !File.Exists(Path.Combine(folder, "LICENSE.txt")) || configs.Length != 1 ||
                    !File.Exists(Path.ChangeExtension(configs[0], ".dll")) ||
                    !File.Exists(Path.ChangeExtension(configs[0], ".zip")))
                    throw new InvalidOperationException("内置 Python 资源不完整，请重新获取安装程序。");
            }
        }

        private static string Invoke(string args, int seconds, bool install)
        {
            if (!Environment.Is64BitOperatingSystem)
                throw new InvalidOperationException("此安装程序需要 Windows x64。");
            try
            {
                string stage = Path.Combine(Path.GetTempPath(), "Continuo-" + Guid.NewGuid().ToString("N"));
                var acl = new DirectorySecurity();
                acl.SetAccessRuleProtection(true, false);
                using (WindowsIdentity owner = WindowsIdentity.GetCurrent())
                    acl.AddAccessRule(new FileSystemAccessRule(owner.User, FileSystemRights.FullControl,
                        InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit,
                        PropagationFlags.None, AccessControlType.Allow));
                Directory.CreateDirectory(stage, acl);
                try
                {
                    Extract(stage, false);
                    Extract(stage, true);
                    if (install)
                        args += " " + Quote("--embedded-runtime=" + Path.Combine(stage, "Python.zip"));
                    string python = Path.Combine(stage, "runtime", "python.exe");
                    return Execute(python, Flags + args, Path.Combine(stage, "Project-Assistant"), seconds);
                }
                finally
                {
                    Directory.Delete(stage, true);
                }
            }
            catch (Exception e)
            {
                if (e is InvalidOperationException) throw;
                throw new InvalidOperationException("无法运行安装程序，请检查临时目录权限和文件完整性。" + e.Message, e);
            }
        }

        public static string Probe()
        {
            string version = Invoke("-c " + Quote(CheckPython), 30, false);
            if (!Regex.IsMatch(version, @"\A3\.\d+\.\d+\z"))
                throw new InvalidOperationException("内置 Python 检查未通过，请重新获取安装程序。");
            return "内置 Python " + version;
        }

        private static string Inspect(string workspace, bool hooks)
        {
            if (!LocalDrivePath(workspace)) throw new InvalidOperationException("请选择本机完整的工作区路径。");
            return Invoke("-c " + Quote(CheckWorkspace) + " " + Quote(workspace) + (hooks ? " hooks" : ""), 30, false);
        }

        public static string Diagnose(string workspace)
        {
            return Inspect(workspace, false);
        }

        internal sealed class ArchiveReport
        {
            internal string Code, Message;
        }

        internal static ArchiveReport CheckArchive(string workspace)
        {
            string[] parts = Inspect(workspace, true).Split(new[] { '\t' }, 2);
            if (parts.Length != 2) throw new InvalidOperationException("无法读取留档状态，请检查工作区。");
            return new ArchiveReport { Code = parts[0], Message = parts[1] };
        }

        public static string Run(string[] arguments)
        {
            if (arguments == null || arguments.Length == 0 || !LocalDrivePath(arguments[0]))
                throw new InvalidOperationException("请选择本机完整的工作区路径。");
            foreach (string argument in arguments)
            {
                if (argument == "--" || (argument != null &&
                    (argument == "--embedded-runtime" || argument.StartsWith("--embedded-runtime=", StringComparison.Ordinal))))
                    throw new InvalidOperationException("安装器只允许使用内置 Python。");
            }
            return Invoke("install.py " + String.Join(" ", Array.ConvertAll(arguments, Quote)), 600, true);
        }
    }
}
