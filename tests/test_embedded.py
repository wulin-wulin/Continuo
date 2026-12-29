"""Exercise the pinned interpreter without Python on PATH, including backup and recovery."""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from scripts import embedded
    from tools import fetch_runtime as runtime
finally:
    sys.path.pop(0)

MARKER = ".project-assistant.json"
HOOKS = ".codex/hooks.json"
THREAD = "synthetic-release-test"


class CacheTests(unittest.TestCase):
    def test_wrong_download_or_cached_bytes_are_rejected_before_build(self):
        temp = Path(self.enterContext(TemporaryDirectory())).resolve()
        with (
            patch.object(runtime.urllib.request, "urlopen", return_value=io.BytesIO(b"wrong")),
            self.assertRaises(ValueError),
        ):
            runtime.fetch(temp)
        path = temp / runtime.CACHE
        self.assertFalse(path.exists())
        path.write_bytes(b"keep")
        with (
            patch.object(runtime.urllib.request, "urlopen", side_effect=AssertionError),
            self.assertRaises(ValueError),
        ):
            runtime.fetch(temp)
        self.assertEqual(path.read_bytes(), b"keep")
        with self.assertRaises(ValueError):
            embedded.bundle(path)


@unittest.skipUnless(
    sys.platform == "win32" and (ROOT / runtime.CACHE).is_file(),
    "Windows and tools/fetch_runtime.py cache required",
)
class EmbeddedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = Path(cls.enterClassContext(TemporaryDirectory())).resolve()
        with zipfile.ZipFile(io.BytesIO(runtime.read(ROOT))) as z:
            z.extractall(cls.stage)
        cls.python = cls.stage / "python.exe"

    def setUp(self):
        self.temp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.temp / "中文 & 外文 测试"
        self.env = dict(
            os.environ, PATH="", PYTHONHOME="missing", PYTHONPATH=str(self.temp), CODEX_THREAD_ID=THREAD
        )
        (self.temp / "sitecustomize.py").write_text("raise SystemExit(99)", encoding="utf8")

    def call(self, command, *, cwd=None, payload=None, reject=False):
        p = subprocess.run(
            command,
            cwd=cwd or self.root,
            check=False,
            env=self.env,
            capture_output=True,
            input=json.dumps(payload, ensure_ascii=False).encode() if payload else b"",
            timeout=45,
        )
        error = p.stderr.decode("utf8")
        self.assertNotIn("Traceback", error)
        self.assertEqual(bool(p.returncode), reject, error or str(p.stdout))
        return (p.stderr if reject else p.stdout).decode("utf8")

    def install(self, *args, portable=False, reject=False):
        flags = [] if portable else ["--embedded-runtime=" + str(ROOT / runtime.CACHE)]
        return self.call(
            [
                self.python,
                "-I",
                "-S",
                "-X",
                "utf8",
                "-B",
                ROOT / "install.py",
                self.root,
                *args,
                *flags,
            ],
            cwd=self.temp,
            reject=reject,
        )

    def script(self, name, *args):
        return self.call([self.root / embedded.EXE, "-X", "utf8", "-B", f"scripts/{name}.py", *args])

    def emit(self, event, turn="turn1", **kwargs):
        command = json.loads((self.root / HOOKS).read_bytes())["hooks"][event][0]["hooks"][0]["command"]
        # Codex runs the configured command through the session shell. Keep PATH empty.
        self.assertTrue(
            command.replace('"', "").startswith((self.root / embedded.EXE).as_posix() + " "), command
        )
        shell = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
        payload = dict(
            session_id=THREAD, turn_id=turn, hook_event_name=event, cwd=str(self.root), **kwargs
        )
        return json.loads(self.call(f'"{shell}" /d /s /c "{command}"', payload=payload))

    def snapshot(self):
        return {
            p.relative_to(self.root): hashlib.sha256(p.read_bytes()).digest()
            for p in self.root.rglob("*")
            if p.is_file()
        }

    def assert_runtime(self):
        meta = json.loads((self.root / MARKER).read_bytes())
        self.assertEqual(meta["runtime"], embedded.IDENTITY)
        ok, message = embedded.status(self.root, meta)
        self.assertTrue(ok, message)
        self.assertTrue((self.root / embedded.DIRECTORY / "LICENSE.txt").is_file())
        for name in (
            "AGENTS.md",
            ".agents/skills/project-assistant/SKILL.md",
            "README.md",
            "docs/tasks.md",
        ):
            text = (self.root / name).read_text(encoding="utf8")
            self.assertNotIn("python -X utf8 -B scripts/", text, name)
            self.assertIn(embedded.COMMAND, text, name)

    def test_four_generated_hooks_pair_and_restore_without_host_python(self):
        self.install("--auto-memory")
        self.assert_runtime()
        self.assertIn(
            embedded.COMMAND,
            self.emit("SessionStart", source="startup")["hookSpecificOutput"]["additionalContext"],
        )
        self.emit("UserPromptSubmit", turn="dropped", prompt="【留档】中断记录")
        self.emit("Interrupt", turn="dropped")
        self.assertFalse(list((self.root / "memory/pending").glob("*.json")))
        question = "我们决定以后统一采用单页排版方案。"
        context = self.emit("UserPromptSubmit", prompt=question)["hookSpecificOutput"][
            "additionalContext"
        ]
        token = re.search(r"H-[0-9a-f]{20}\.[0-9a-f]{16}", context).group()
        self.assertIn(embedded.COMMAND, context)
        self.script(
            "auto_memory", "keep", token, "project", "decision", "排版方案选择", "统一采用单页排版。"
        )
        self.emit("Stop", last_assistant_message="排版已确认", stop_hook_active=False)
        key = token.split(".")[0]
        self.assertIn(key, self.script("desk", "find", "排版方案"))
        self.assertIn(question, self.script("desk", "show", key))
        backup = self.temp / "私有备份.zip"
        self.install("--upgrade", "--backup-to", backup)
        with zipfile.ZipFile(backup) as z:
            self.assertFalse(any(n.startswith(".continuo/") for n in z.namelist()))
            self.assertFalse(any("tutorial" in n for n in z.namelist()))
            self.root = self.temp / "从备份恢复 到新目录"
            z.extractall(self.root)
        self.install("--upgrade")
        self.assert_runtime()
        self.assertTrue((self.root / "docs/hooks.md").is_file())
        self.assertIn("排版已确认", self.script("desk", "show", key))
        self.emit("SessionStart", source="startup")
        self.script("configure", "disable")
        self.assertFalse((self.root / HOOKS).exists())
        self.script("configure", "enable")
        self.emit("SessionStart", source="startup")
        self.assert_runtime()
        self.script("desk", "verify")

    def test_portable_hook_upgrade_uses_embedded_python(self):
        self.install("--auto-memory", portable=True)
        original = (self.root / HOOKS).read_bytes()
        self.install("--upgrade")
        self.assert_runtime()
        self.assertNotEqual(original, (self.root / HOOKS).read_bytes())
        self.emit("SessionStart", source="startup")

    def test_embedded_hook_upgrade_repair_and_no_downgrade(self):
        self.install("--auto-memory")
        hooks = (self.root / HOOKS).stat()
        marker = self.root / MARKER
        old = json.loads(marker.read_bytes())
        old["version"] = "0.5.0"
        (self.root / "docs/hooks.md").unlink()
        del old["managed"]["docs/hooks.md"]
        retired = ("scripts/tutorial.py", "docs/tutorial.md")
        for key in retired:
            (self.root / key).write_bytes(b"retired")
            old["managed"][key] = hashlib.sha256(b"retired").hexdigest()
        marker.write_text(json.dumps(old), encoding="utf8")
        files = ("PROJECT.md", "PROFILE.md", "NOW.md", "memory/INDEX.md", "memory/desk.sqlite3")
        data = {k: (self.root / k).read_bytes() for k in files}
        self.install("--upgrade")
        self.assert_runtime()
        self.assertEqual(data, {k: (self.root / k).read_bytes() for k in files})
        updated = (self.root / HOOKS).stat()
        self.assertEqual((updated.st_ino, updated.st_mtime_ns), (hooks.st_ino, hooks.st_mtime_ns))
        for name in retired:
            self.assertFalse((self.root / name).exists())
        self.emit("SessionStart", source="startup")
        self.assertIn("EXE", self.install("--upgrade", portable=True, reject=True))
        (self.root / embedded.EXE).unlink()
        (self.root / embedded.DIRECTORY / "python314._pth").write_bytes(b"broken")
        self.install("--upgrade")
        self.assert_runtime()
        self.script("desk", "verify")
        extra = self.root / embedded.DIRECTORY / "unmanaged.py"
        extra.write_bytes(b"private")
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(before, self.snapshot())

    def test_migration_leaves_foreign_files_alone_and_rolls_back_on_failure(self):
        self.install(portable=True)
        folder = self.root / embedded.DIRECTORY
        folder.mkdir(parents=True)
        (folder / "python.exe").write_bytes(b"foreign")
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(before, self.snapshot())
        (folder / "python.exe").unlink()
        folder.rmdir()
        folder.parent.rmdir()
        (self.root / "NOW.md").write_bytes(b"broken")
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(before, self.snapshot())
        self.assertFalse(folder.parent.exists())

    def test_hardlinks_block_repair(self):
        self.install()
        licence = self.root / embedded.DIRECTORY / "LICENSE.txt"
        outside = self.temp / "other"
        os.link(licence, outside)
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(before, self.snapshot())
        self.assertTrue(licence.samefile(outside))


if __name__ == "__main__":
    unittest.main()
