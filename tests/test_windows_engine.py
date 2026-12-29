"""Exercise the shipping .NET backend with embedded ZIPs and temporary workspaces."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from tools import fetch_runtime, package
finally:
    sys.path.pop(0)
CSC = Path(os.environ.get("SystemRoot", "")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
HARNESS = """
using System;
using System.Text;
using Continuo;
class Harness {
    static int Main(string[] args) {
        Console.OutputEncoding = new UTF8Encoding(false);
        try {
            if (args[0] == "probe") {
                Console.WriteLine(Engine.Probe());
            } else if (args[0] == "diagnose") {
                Console.WriteLine(Engine.Diagnose(args[1]));
            } else {
                Console.WriteLine(Engine.Run(args));
            }
            return 0;
        } catch (InvalidOperationException e) {
            Console.Error.WriteLine(e.Message);
            return 1;
        }
    }
}
"""


@unittest.skipUnless(
    sys.platform == "win32" and CSC.is_file(), "Windows .NET Framework compiler required"
)
class WindowsEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = ROOT / fetch_runtime.CACHE
        if not cls.runtime.is_file():
            raise unittest.SkipTest(
                "缺少内置 Python 缓存，请先运行 python -X utf8 -B tools/fetch_runtime.py"
            )
        cls.temp = Path(cls.enterClassContext(tempfile.TemporaryDirectory())).resolve()
        cls.checksum = cls.temp / "Python.sha256"
        cls.checksum.write_text(f"{fetch_runtime.DIGEST}  {fetch_runtime.FILENAME}\n", encoding="ascii")
        base = cls.temp / "source"
        for name in package.FILES:
            dest = base / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, dest)
        cls.zip, cls.digest = package.build(base)
        (cls.temp / "harness.cs").write_text(HARNESS, encoding="utf8")
        cls.exe = cls.compile("main", cls.zip, cls.digest)

    @classmethod
    def compile(cls, name, payload, digest, runtime=None, checksum=None):
        target = cls.temp / f"{name}.exe"
        subprocess.run(
            [
                str(CSC),
                "/nologo",
                "/codepage:65001",
                "/r:System.IO.Compression.dll",
                f"/out:{target}",
                f"/resource:{payload},Payload.zip",
                f"/resource:{digest},Payload.sha256",
                f"/resource:{runtime or cls.runtime},Python.zip",
                f"/resource:{checksum or cls.checksum},Python.sha256",
                str(cls.temp / "harness.cs"),
                str(ROOT / "windows/Engine.cs"),
            ],
            cwd=cls.temp,
            check=True,
            timeout=30,
        )
        return target

    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory(dir=self.temp)))
        self.target = self.dir / "测试 & 设计（2）"
        self.env = dict(
            os.environ,
            TEMP=str(self.dir),
            TMP=str(self.dir),
            PATH="",
            PYTHONHOME="missing",
            PYTHONPATH="missing",
        )

    def execute(self, *args, exe=None, reject=False):
        result = subprocess.run(
            [str(exe or self.exe), *args],
            cwd=self.dir,
            check=False,
            env=self.env,
            text=True,
            capture_output=True,
            encoding="utf8",
            timeout=45,
        )
        self.assertEqual(result.returncode, 1 if reject else 0, result.stderr + result.stdout)
        self.assertFalse(list(self.dir.glob("Continuo-*")), "leftover staging directory")
        return result.stderr if reject else result.stdout

    def test_probe_and_installed_runtime_without_python_on_path(self):
        self.assertEqual(self.execute("probe").strip(), f"内置 Python {fetch_runtime.VERSION}")
        self.execute(self.target)
        python = self.target / ".continuo/python/python.exe"
        self.assertTrue(python.is_file())
        result = subprocess.run(
            [str(python), "-X", "utf8", "-B", "scripts/desk.py", "brief"],
            cwd=self.target,
            check=False,
            env=self.env,
            capture_output=True,
            encoding="utf8",
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.strip())

    def test_reject_override_and_corrupt_runtime_before_writing_workspace(self):
        bad = self.dir / "bad.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("../python.exe", "no")
        for args in (("--embedded-runtime", bad), (f"--embedded-runtime={bad}",)):
            self.assertIn("只允许使用内置", self.execute(self.target, *args, reject=True))
        exe = self.compile("corrupt", self.zip, self.digest, bad)
        for args in (("probe",), ("diagnose", self.target), (self.target,)):
            self.assertIn("内置 Python 资源校验失败", self.execute(*args, exe=exe, reject=True))
        digest = self.dir / "bad.sha256"
        digest.write_text(hashlib.sha256(bad.read_bytes()).hexdigest(), encoding="ascii")
        exe = self.compile("unsafe", self.zip, self.digest, bad, digest)
        self.assertIn("异常", self.execute(self.target, exe=exe, reject=True))
        self.assertFalse(self.target.exists())

    def test_hooks_run_in_windows_shells_without_python_on_path(self):
        self.execute(self.target, "--auto-memory")
        config = json.loads((self.target / ".codex/hooks.json").read_text(encoding="utf8"))
        hook = config["hooks"]["SessionStart"][0]["hooks"][0]
        command = hook.get("commandWindows", hook["command"])
        # Codex dispatches through a shell. Avoid direct CreateProcess semantics here.
        system = Path(os.environ["SystemRoot"]) / "System32"
        shells = {"cmd": f'"{system / "cmd.exe"}" /d /c "{command}"'}
        for name, path in (
            ("powershell", system / "WindowsPowerShell/v1.0/powershell.exe"),
            ("pwsh", shutil.which("pwsh.exe")),
        ):
            if path:
                shells[name] = [str(path), "-NoProfile", "-NonInteractive", "-Command", command]
        cwd = self.target / "docs"
        event = {
            "hook_event_name": "SessionStart",
            "session_id": "private-windows-test",
            "cwd": str(cwd),
            "source": "startup",
        }
        for name, invocation in shells.items():
            with self.subTest(shell=name):
                result = subprocess.run(
                    invocation,
                    cwd=cwd,
                    env=self.env,
                    input=json.dumps(event).encode(),
                    check=False,
                    capture_output=True,
                    timeout=15,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                startup = json.loads(result.stdout)["hookSpecificOutput"]
                self.assertEqual(startup["hookEventName"], "SessionStart")
                self.assertIn(r".\.continuo\python\python.exe", startup["additionalContext"])

    def test_hooks_refuse_powershell_smart_quotes_before_creating_files(self):
        path = self.dir / "项目“访谈”"
        self.assertIn("命令展开字符", self.execute(path, "--auto-memory", reject=True))
        self.assertFalse(path.exists())

    def test_unicode_quotes_backslashes_and_upgrade(self):
        title = '手册 & 案例 "第二版"'
        goal = '--draft "第一版" %PATH% ' + "\\" * 3
        result = self.execute(self.target, "--name", title, f"--goal={goal}")
        self.assertIn(str(self.target), result)
        project = (self.target / "PROJECT.md").read_text(encoding="utf8")
        self.assertIn(title, project)
        self.assertIn(goal, project)
        self.assertFalse((self.target / ".codex/hooks.json").exists())
        db = self.target / "memory/desk.sqlite3"
        before = db.read_bytes()
        self.execute(str(self.target) + "\\", "--upgrade")
        self.assertEqual(db.read_bytes(), before)
        self.assertEqual((self.target / "PROJECT.md").read_text(encoding="utf8"), project)
        report = self.execute("diagnose", self.target)
        self.assertIn("摘要模式", report)
        self.assertNotIn("教程", report)

    def test_upgrade_with_requested_backup(self):
        self.execute(self.target)
        backup = self.dir / "备份 & 归档.zip"
        output = self.execute(self.target, "--upgrade", f"--backup-to={backup}")
        self.assertIn(str(backup), output)
        with zipfile.ZipFile(backup) as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("memory/desk.sqlite3", archive.namelist())
            self.assertIn("PROJECT.md", archive.namelist())
        initial = backup.read_bytes()
        self.execute(self.target, "--upgrade", "--backup-to", backup, reject=True)
        self.assertEqual(backup.read_bytes(), initial)

    def test_diagnosis_is_read_only_and_never_runs_target_scripts(self):
        self.execute(self.target, "--goal", "工作区正文不显示", "--auto-memory")
        for name in ["doctor.py", "configure.py"]:
            (self.target / "scripts" / name).write_text(
                "raise RuntimeError('unexpected')", encoding="utf8"
            )

        def contents():
            return {p: p.read_bytes() for p in self.target.rglob("*") if p.is_file()}

        before = contents()
        result = self.execute("diagnose", self.target)
        self.assertEqual(contents(), before)
        self.assertIn("需核对", result)
        self.assertNotIn("教程", result)
        self.assertIn("已配置", result)
        self.assertNotIn("工作区正文不显示", result)
        self.assertNotIn("unexpected", result)

        # A broken local interpreter must still be diagnosable from the verified EXE.
        (self.target / ".continuo/python/python.exe").write_bytes(b"must not run")
        before = contents()
        result = self.execute("diagnose", self.target)
        self.assertEqual(contents(), before)
        self.assertIn("内置 Python 未通过校验", result)

    def test_refuse_invalid_target_and_do_not_overwrite(self):
        self.target.mkdir()
        marker = self.target / "PROJECT.md"
        marker.write_bytes(b"preserved")
        self.assertIn("工作区", self.execute("diagnose", self.target, reject=True))
        self.assertIn("安装未完成", self.execute(self.target, reject=True))
        self.assertEqual(marker.read_bytes(), b"preserved")
        self.assertEqual(list(self.target.iterdir()), [marker])
        self.assertIn("路径", self.execute("relative", reject=True))

    def test_reject_modified_payload_and_unexpected_names(self):
        bad = self.dir / "payload.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("Project-Assistant/../unexpected.txt", "no")
        exe = self.compile("invalid-hash", bad, self.digest)
        self.assertIn("校验失败", self.execute(self.target, exe=exe, reject=True))
        digest = self.dir / "payload.sha256"
        digest.write_text(hashlib.sha256(bad.read_bytes()).hexdigest(), encoding="ascii")
        exe = self.compile("invalid-entry", bad, digest)
        self.assertIn("异常", self.execute(self.target, exe=exe, reject=True))
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
