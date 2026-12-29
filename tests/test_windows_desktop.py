"""Windows desktop handoff. The only process we start is our own disposable receiver."""

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from tools import build_windows
finally:
    sys.path.pop(0)


HARNESS = r"""
using System;
using System.IO;
using Continuo;

class Receiver
{
    static int Main(string[] args)
    {
        string log = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "received.txt");
        if (args[0] == "--open-project") {
            // Observe argv after Windows has parsed the actual launch arguments.
            File.WriteAllLines(log + ".tmp", args);
            File.Move(log + ".tmp", log);
            return 0;
        }
        if (args[0] == "probe") {
            // Discovery only. This never calls CodexDesktop.Open or activates a real client.
            string alias = CodexDesktop.ExecutionAlias();
            if (alias != null && !Path.IsPathRooted(alias)) return 3;
            File.WriteAllText(log, CodexDesktop.Installed() ? "installed" : "absent");
            return 0;
        }
        string receiver = typeof(Receiver).Assembly.Location;
        string target = args[0]=="no-alias" ? null :
            args[0]=="broken-alias" ? receiver+".missing" : receiver;
        try {
            CodexDesktop.Dispatch(args[1], args[0]!="uninstalled", target, (id,command) => {
                File.AppendAllLines(log,new [] {id,command});
            });
            return 0;
        } catch (DirectoryNotFoundException) { return 4; }
          catch (FileNotFoundException) { return 5; }
    }
}
"""


@unittest.skipUnless(sys.platform == "win32", "Desktop integration requires Windows")
class DesktopLaunchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = Path(cls.enterClassContext(tempfile.TemporaryDirectory())).resolve()
        cls.receiver = cls.temp / "Desktop Receiver.exe"
        (cls.temp / "Receiver.cs").write_text(HARNESS, encoding="utf8")
        build_windows.compile_cs(
            [
                "/target:winexe",
                "/out:" + cls.receiver.name,
                "Receiver.cs",
                str(ROOT / "windows/Engine.cs"),
                str(ROOT / "windows/CodexDesktop.cs"),
            ],
            cls.temp,
        )
        cls.log = cls.temp / "received.txt"

    @classmethod
    def tearDownClass(cls):
        # Dispatch returns before the child finishes exiting. Windows may
        # still hold this test executable open after the log is published.
        deadline = time.monotonic() + 5
        while True:
            try:
                cls.receiver.unlink(missing_ok=True)
                return
            except PermissionError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)

    def setUp(self):
        self.log.unlink(missing_ok=True)
        self.work = (
            Path(self.enterContext(tempfile.TemporaryDirectory(dir=self.temp)))
            / "编写 & 100% (第一册) $稿件 #1"
        )
        self.work.mkdir()
        for name in ("PROJECT.md", ".project-assistant.json"):
            (self.work / name).touch()

    def request(self, mode, *, path=None, expected=0):
        result = subprocess.run(
            [self.receiver, mode, path or self.work],
            check=False,
            timeout=15,
            cwd=self.temp,
            env=dict(os.environ, PATH=""),
        )
        self.assertEqual(result.returncode, expected)
        if expected:
            self.assertFalse(self.log.exists())
            return None
        deadline = time.monotonic() + 10
        while not self.log.exists() and time.monotonic() < deadline:
            time.sleep(0.025)
        self.assertTrue(self.log.is_file())
        return self.log.read_text(encoding="utf-8-sig").splitlines()

    def test_discovery_does_not_need_command_line_tools(self):
        self.assertIn(self.request("probe"), (["installed"], ["absent"]))

    def test_real_process_receives_only_the_switch_and_one_literal_path(self):
        self.assertEqual(
            self.request("alias", path=str(self.work) + "\\"), ["--open-project", str(self.work)]
        )

    def test_activation_fallback_has_only_the_packaged_app_and_quoted_path(self):
        for mode in ("no-alias", "broken-alias"):
            self.log.unlink(missing_ok=True)
            self.assertEqual(
                self.request(mode), ["OpenAI.Codex_2p2nqsd0c76g0!App", f'--open-project "{self.work}"']
            )

    def test_no_launch_for_missing_app_moved_or_invalid_workspace(self):
        self.request("uninstalled", expected=5)
        self.request("alias", path="relative", expected=4)
        self.request("alias", path=self.work / "missing", expected=4)
        (self.work / "PROJECT.md").unlink()
        self.request("alias", expected=4)


if __name__ == "__main__":
    unittest.main()
