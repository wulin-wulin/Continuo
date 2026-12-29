"""Build the actual EXE in a disposable directory and drive it without any desktop interaction."""

import hashlib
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
    from tools import build_windows as build
    from tools import fetch_runtime
finally:
    sys.path.pop(0)


def exercise(folder, exe):
    folder = Path(folder)
    app = folder / "Continuo.exe"
    build.compile_cs(
        ["/target:exe", "/platform:x64", "/out:shell.exe", str(ROOT / "tests/WindowsShell.cs")],
        folder,
    )
    subprocess.run([str(folder / "shell.exe"), str(exe)], cwd=folder, check=True, timeout=60)
    (folder / "Continuo.sha256").write_text(hashlib.sha256(app.read_bytes()).hexdigest(), encoding="ascii")
    build.compile_cs(
        ["/target:exe", "/out:deployment-test.exe", "/resource:Continuo.exe,Continuo.exe",
         "/resource:Continuo.sha256,Continuo.sha256", str(ROOT / "windows/Deployment.cs"),
         str(ROOT / "tests/DeploymentTest.cs")],
        folder,
    )
    subprocess.run([str(folder / "deployment-test.exe")], cwd=folder, check=True, timeout=60)
    build.compile_cs(
        ["/target:exe", "/out:projects-test.exe", str(ROOT / "tests/ProjectsTest.cs"),
         *(str(ROOT / "windows" / name) for name in ("Projects.cs", "WorkspaceLocations.cs", "Engine.cs"))],
        folder,
    )
    subprocess.run([str(folder / "projects-test.exe")], cwd=folder, check=True, timeout=30)
    harness = Path(folder) / "screen.exe"
    build.compile_cs(
        ["/target:exe", "/platform:x64", f"/reference:{app.name}", "/out:screen.exe", str(ROOT / "tests/WindowsUI.cs")],
        folder,
    )
    workspace = Path(folder) / "工作区 & 笔记"
    env = dict(
        os.environ,
        TEMP=str(folder),
        TMP=str(folder),
        PATH="",
        PYTHONHOME="missing",
        PYTHONPATH="missing",
    )
    subprocess.run([str(harness), str(workspace)], cwd=folder, env=env, check=True, timeout=100)
    return workspace


@unittest.skipUnless(sys.platform == "win32", "WPF is Windows only")
class GuiTest(unittest.TestCase):
    def test_visible_flow_without_opening_a_desktop_window(self):
        cache = fetch_runtime.CACHE
        if not (ROOT / cache).is_file():
            self.skipTest("缺少内置 Python 缓存，请先运行 python -X utf8 -B tools/fetch_runtime.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "source"
            for name in build.package.FILES + build.SOURCES + build.BRANDING + (cache,):
                (root / name).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(ROOT / name, root / name)
            exe, sidecar, _, _ = build.build(root)
            self.assertEqual(
                hashlib.sha256(exe.read_bytes()).hexdigest(), sidecar.read_text().split()[0]
            )
            work = exercise(Path(tmp), exe)
            self.assertFalse(list(work.parent.glob("Continuo-*/")), "leftover staging directory")
            self.assertIn("社区步行手册", (work / "PROJECT.md").read_text(encoding="utf8"))
            (backup,) = work.parent.glob("*.zip")
            with zipfile.ZipFile(backup) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.read("PROJECT.md"), (work / "PROJECT.md").read_bytes())
            for suffix in ("", "-hooks", "-manual"):
                target = work.with_name(work.name + suffix)
                self.assertTrue((target / ".project-assistant.json").is_file())
                self.assertEqual((target / ".codex/hooks.json").is_file(), suffix == "-hooks")
                for old in ("scripts/tutorial.py", "docs/tutorial.md", "memory/tutorial.sqlite3"):
                    self.assertFalse((target / old).exists(), old)
            for frame in ("install", "ready", "welcome", "library", "settings", "narrow", "archive",
                          "archive-narrow", "summary",
                          "create", "pinned", "finish", "upgrade", "check", "hooks", "unavailable"):
                self.assertGreater((work.parent / (frame + ".png")).stat().st_size, 10000)


if __name__ == "__main__":
    unittest.main()
