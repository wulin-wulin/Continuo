"""Offline recovery and negative paths against synthetic, isolated projects."""

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

INSTALL = Path(__file__).resolve().parents[1] / "install.py"


class UpgradeSafetyTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "一期 展览"
        self.zip = self.base / "备份.zip"

    def command(self, *args, reject=False):
        cli = [sys.executable]
        if args[0] == INSTALL:
            cli += ["-I", "-S"]
        response = subprocess.run(
            [*cli, "-X", "utf8", "-B", *args],
            cwd=self.base,
            capture_output=True,
            check=False,
            encoding="utf8",
            timeout=45,
        )
        self.assertNotIn("Traceback", response.stderr)
        self.assertEqual(response.returncode == 0, not reject, response.stderr or response.stdout)
        return response.stdout + response.stderr

    def run_tool(self, script, *args):
        return self.command(self.root / "scripts" / (script + ".py"), *args)

    def upgrade(self, *, reject=False):
        return self.command(INSTALL, self.root, "--upgrade", "--backup-to", self.zip, reject=reject)

    def snapshot(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_recover_to_new_workspace_with_task_history_and_legacy_state(self):
        self.command(
            INSTALL,
            self.root,
            "--name",
            "测试项目",
            *(["--auto-memory"] if sys.platform == "win32" else []),
        )
        legacy = "memory/tutorial.sqlite3"
        with closing(sqlite3.connect(self.root / legacy)) as db, db:
            db.execute("CREATE TABLE progress (step TEXT)")
            db.execute("INSERT INTO progress VALUES ('paused')")
        original = (self.root / legacy).read_bytes()
        self.run_tool(
            "desk",
            "task",
            "T1",
            "--title",
            "制作展台",
            "--state",
            "next",
            "--step",
            "现场测量",
            "--evidence",
            "布展会",
        )
        self.run_tool("desk", "claim", "T1", "--owner", "设计师", "--version", "1")
        self.run_tool(
            "desk",
            "note",
            "D1",
            "--kind",
            "decision",
            "--title",
            "尺寸",
            "--summary",
            "宽度两米",
            "--source",
            "记录",
        )
        self.run_tool("desk", "review", "preview", "D1")
        self.assertEqual(1, self.reviews())
        (self.root / "PROFILE.md").write_text("先给结论", encoding="utf8")
        (self.root / "memory/auto.paused").touch()
        for rel in (
            ".git/config",
            "memory/hook-receipts.json",
            ".env",
            "memory/records/other.md",
            "作品.md",
            "memory/pending/noise.txt",
            "scripts/not_managed.py",
        ):
            p = self.root / rel
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_text("unrelated-unique-data", encoding="utf8")
        # Simulate the previous managed file set, including untrusted old program code.
        marker = self.root / ".project-assistant.json"
        meta = json.loads(marker.read_bytes())
        meta.update(version="0.5.0")
        (self.root / "docs/hooks.md").unlink()
        del meta["managed"]["docs/hooks.md"]
        retired = ("scripts/tutorial.py", "docs/tutorial.md")
        old = b"raise RuntimeError('do not run retired code')"
        for name in retired:
            (self.root / name).write_bytes(old)
            meta["managed"][name] = hashlib.sha256(old).hexdigest()
        marker.write_text(json.dumps(meta), encoding="utf8")
        self.assertIn("明文备份", self.upgrade())
        self.assertEqual(1, self.reviews())
        self.assertEqual(original, (self.root / legacy).read_bytes())
        restored = self.base / "恢复 工作台"
        with zipfile.ZipFile(self.zip) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(json.loads(z.read(".project-assistant.json")), meta)
            self.assertEqual(
                z.read("memory/records/D1.md"), (self.root / "memory/records/D1.md").read_bytes()
            )
            for name in retired:
                self.assertFalse((self.root / name).exists())
                self.assertEqual(z.read(name), old)
            self.assertNotIn(".upgrading", z.namelist())
            for name in z.namelist():
                self.assertNotIn("pending/", name)
                self.assertNotIn(b"unrelated-unique-data", z.read(name))
            z.extractall(restored)
        self.root = restored
        self.assertEqual(0, self.reviews())
        self.command(INSTALL, restored, "--upgrade")
        self.assertTrue((restored / "memory/auto.paused").is_file())
        self.assertIn("测试项目", self.run_tool("desk", "brief"))
        self.assertIn("先给结论", self.run_tool("desk", "brief"))
        self.assertIn("设计师", self.run_tool("desk", "timeline", "T1"))
        self.assertIn("宽度两米", self.run_tool("desk", "show", "D1"))
        self.assertTrue((restored / legacy).is_file())
        with closing(sqlite3.connect(restored / legacy)) as db:
            self.assertEqual(db.execute("SELECT step FROM progress").fetchone(), ("paused",))
        for name in retired:
            self.assertFalse((restored / name).exists())
        self.run_tool("desk", "verify")
        if sys.platform == "win32":
            self.assertIn(restored.as_posix(), (restored / ".codex/hooks.json").read_text("utf8"))

    def reviews(self):
        with closing(sqlite3.connect(self.root / "memory/desk.sqlite3")) as db:
            return db.execute("SELECT COUNT(*) FROM memory_reviews").fetchone()[0]

    def test_snapshot_includes_committed_wal_and_excludes_uncommitted_change(self):
        self.command(INSTALL, self.root)
        with closing(sqlite3.connect(self.root / "memory/desk.sqlite3")) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
            db.execute("UPDATE memory_policy SET threshold=8")
            db.commit()
            db.execute("UPDATE memory_policy SET threshold=9")
            self.upgrade()
            db.rollback()
        with zipfile.ZipFile(self.zip) as z:
            sql = z.extract("memory/desk.sqlite3", self.base / "snapshot")
            self.assertFalse(any(name.endswith(("-wal", "-journal", "-shm")) for name in z.namelist()))
        with closing(sqlite3.connect(sql)) as db:
            self.assertEqual(db.execute("SELECT threshold FROM memory_policy").fetchone(), (8,))

    def test_wrong_destination_existing_archive_or_bad_projection_prevents_update(self):
        self.command(INSTALL, self.root, "--backup-to", self.zip, reject=True)
        self.assertFalse(self.root.exists())
        self.command(INSTALL, self.root)
        self.zip.write_bytes(b"original")
        files = self.snapshot()
        for invalid in (
            self.zip,
            self.base / "new.txt",
            self.root / "memory/backup.zip",
            self.base / "missing/x.zip",
        ):
            self.command(INSTALL, self.root, "--upgrade", "--backup-to", invalid, reject=True)
            self.assertEqual(files, self.snapshot())
        self.assertEqual(self.zip.read_bytes(), b"original")
        (self.root / "NOW.md").write_text("inconsistent", encoding="utf8")
        files = self.snapshot()
        self.zip = self.base / "should-not-exist.zip"
        self.upgrade(reject=True)
        self.assertFalse(self.zip.exists())
        self.assertEqual(files, self.snapshot())

    def test_newer_workspace_version_or_pending_capture_never_backed_up_or_overwritten(self):
        self.command(INSTALL, self.root)
        marker = self.root / ".project-assistant.json"
        original = marker.read_bytes()
        for invalid in ("0.99.100", "10.0.0-beta.1", "corrupt"):
            marker.write_text(json.dumps({**json.loads(original), "version": invalid}), encoding="utf8")
            files = self.snapshot()
            self.upgrade(reject=True)
            self.assertEqual(files, self.snapshot())
            self.assertFalse(self.zip.exists())
        marker.write_bytes(original)
        pending = self.root / "memory/pending"
        pending.mkdir(exist_ok=True)
        (pending / "H-123.json").write_bytes(b"pending")
        files = self.snapshot()
        self.upgrade(reject=True)
        self.assertEqual(files, self.snapshot())
        self.assertFalse(self.zip.exists())

    def test_unsafe_projection_link_is_refused_before_backup(self):
        self.command(INSTALL, self.root)
        report = self.root / "NOW.md"
        outside = self.base / "external.md"
        os.link(report, outside)
        self.upgrade(reject=True)
        self.assertFalse(self.zip.exists())
        self.assertEqual(report.read_bytes(), outside.read_bytes())

    def test_dangerous_location_and_redirected_path(self):
        for location in (self.base / ".codex" / "stuff", self.base / ".git", self.base / ".agents"):
            self.command(INSTALL, location, reject=True)
            self.assertFalse(location.exists())
        self.command(INSTALL, self.root)
        self.command(INSTALL, self.root / "child", reject=True)
        self.assertFalse((self.root / "child").exists())
        other = self.base / "elsewhere"
        other.mkdir()
        alias = self.base / "linked"
        try:
            alias.symlink_to(other, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                raise
            subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "New-Item -ItemType Junction -Path $env:LINK_DIR -Target $env:LINK_TO -ErrorAction Stop | Out-Null",
                ],
                env={**os.environ, "LINK_DIR": str(alias), "LINK_TO": str(other)},
                capture_output=True,
                check=True,
                timeout=15,
            )
        self.command(INSTALL, alias / "child", reject=True)
        self.zip = alias / "backup.zip"
        self.upgrade(reject=True)
        self.assertFalse(list(other.iterdir()))

    def test_unmanaged_module_in_target_is_not_loaded_during_verification(self):
        self.command(INSTALL, self.root)
        (self.root / "scripts" / "hashlib.py").write_text(
            "raise RuntimeError('shadow module')", encoding="utf8"
        )
        self.upgrade()
        self.assertTrue(self.zip.is_file())


if __name__ == "__main__":
    unittest.main()
