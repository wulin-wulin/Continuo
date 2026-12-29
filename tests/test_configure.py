"""Tests run in disposable installations; none modify client trust or user settings."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

INSTALLER = Path(__file__).resolve().parents[1] / "install.py"
PYTHON = [sys.executable, "-E", "-S", "-X", "utf8", "-B"]


class ConfigureTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.temp / "编辑部 工作台"
        self.execute(INSTALLER, self.root, cwd=self.temp)
        self.script = self.root / "scripts/configure.py"
        self.hooks = self.root / ".codex/hooks.json"
        self.marker = self.root / ".project-assistant.json"

    def execute(self, *args, cwd=None, reject=False):
        proc = subprocess.run(
            [*PYTHON, *args],
            cwd=cwd or self.root,
            capture_output=True,
            check=False,
            timeout=30,
            encoding="utf-8",
        )
        if reject:
            self.assertNotEqual(proc.returncode, 0, proc.stdout)
            self.assertNotIn("Traceback", proc.stderr)
        else:
            self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stderr if reject else proc.stdout

    def assert_configured(self, enabled):
        meta = json.loads(self.marker.read_bytes())
        self.assertEqual(meta["auto_memory"], enabled)
        self.assertEqual(self.hooks.exists(), enabled)
        self.assertEqual(".codex/hooks.json" in meta["managed"], enabled)
        if enabled:
            raw = self.hooks.read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), meta["managed"][".codex/hooks.json"])
            self.assertIn((self.root / "scripts/hooks.py").as_posix(), raw.decode())
        self.assertFalse((self.root / ".upgrading").exists())

    def test_scoped_to_own_project_and_repair_requires_enabled_mode(self):
        self.execute(self.script, "enable", cwd=self.temp, reject=True)
        self.execute(self.script, "repair", reject=True)
        self.assertFalse((self.temp / ".codex").exists())
        self.assert_configured(False)

    def test_foreign_configuration_never_overwritten(self):
        self.hooks.parent.mkdir()
        content = b'{"custom": true}'
        self.hooks.write_bytes(content)
        original = self.marker.read_bytes()
        for action in ("enable", "disable", "repair"):
            self.execute(self.script, action, reject=True)
            self.assertEqual(self.hooks.read_bytes(), content)
            self.assertEqual(self.marker.read_bytes(), original)

    def test_untrusted_modified_program_not_executed(self):
        program = self.root / "scripts/auto_memory.py"
        program.write_text("from pathlib import Path\nPath('side-effect').touch()\n", encoding="utf8")
        self.execute(self.script, "enable", reject=True)
        self.assertFalse((self.root / "side-effect").exists())
        self.assert_configured(False)

    def test_pending_capture_and_other_installer_stop_changes(self):
        pending = self.root / "memory/pending/H-00000000000000000000.json"
        pending.parent.mkdir()
        pending.write_bytes(b"protected")
        self.assertIn("配对", self.execute(self.script, "disable", reject=True))
        self.assertEqual(pending.read_bytes(), b"protected")
        pending.unlink()
        lock = self.root / ".upgrading"
        lock.write_text("other", encoding="utf8")
        self.execute(self.script, "disable", reject=True)
        self.assertEqual(lock.read_text(encoding="utf8"), "other")

    def test_no_hardlinked_configuration(self):
        self.hooks.parent.mkdir()
        other = self.temp / "other"
        other.write_bytes(b"independent")
        os.link(other, self.hooks)
        self.execute(self.script, "enable", reject=True)
        self.assertEqual(other.read_bytes(), b"independent")

    @unittest.skipUnless(sys.platform == "win32", "Windows generated configuration")
    def test_enable_disable_repair_and_migration(self):
        pause = self.root / "memory/auto.paused"
        pause.touch()
        self.assertIn("仍处于暂停", self.execute(self.script, "enable"))
        self.assert_configured(True)
        original = self.hooks.read_bytes()
        self.hooks.unlink()
        self.execute(self.script, "repair")
        self.assertEqual(original, self.hooks.read_bytes())
        self.assert_configured(True)
        self.root = self.root.rename(self.temp / "新位置")
        self.script = self.root / "scripts/configure.py"
        self.hooks = self.root / ".codex/hooks.json"
        self.marker = self.root / ".project-assistant.json"
        self.execute(self.script, "repair")
        self.assert_configured(True)
        self.assertNotEqual(original, self.hooks.read_bytes())
        self.execute(INSTALLER, self.root, "--upgrade")
        self.assert_configured(True)
        self.execute(self.script, "disable")
        self.assertTrue((self.root / "memory/auto.paused").is_file())
        self.assert_configured(False)

    @unittest.skipUnless(sys.platform == "win32", "Windows generated configuration")
    def test_refuse_modified_hooks_and_revert_verification_failure(self):
        now = self.root / "NOW.md"
        original = now.read_bytes()
        now.write_bytes(b"incorrect")
        self.execute(self.script, "enable", reject=True)
        self.assert_configured(False)
        now.write_bytes(original)
        self.execute(self.script, "enable")
        custom = b'{"hooks":{}}'
        self.hooks.write_bytes(custom)
        for action in ("enable", "repair", "disable"):
            self.execute(self.script, action, reject=True)
            self.assertEqual(custom, self.hooks.read_bytes())


if __name__ == "__main__":
    unittest.main()
