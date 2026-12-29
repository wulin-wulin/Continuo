"""Tutorial behavior using disposable workspaces, including two independent CLI sessions."""

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SPEC = importlib.util.spec_from_file_location("tutorial", SCRIPTS / "tutorial.py")
tutorial = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tutorial)


class TutorialTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / "教程 体验"
        (self.root / "scripts").mkdir(parents=True)
        for name in (
            "desk.py",
            "tutorial.py",
            "taskboard.py",
            "lifecycle.py",
            "review.py",
            "selection.py",
        ):
            shutil.copyfile(SCRIPTS / name, self.root / "scripts" / name)
        self.marker = self.root / ".project-assistant.json"
        self.marker.write_text(json.dumps({"product": "project-assistant"}), encoding="utf8")

    def run_cli(self, *args, reject=False):
        result = subprocess.run(
            [sys.executable, "-E", "-S", "-X", "utf8", "-B", "scripts/tutorial.py", *args],
            cwd=self.root,
            capture_output=True,
            check=False,
            timeout=20,
            encoding="utf8",
        )
        if reject:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def snapshot(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_read_only_hint_and_one_invite_across_competing_sessions(self):
        self.assertEqual(tutorial.mode(self.root), "new")
        self.assertIn("offered", tutorial.hint(self.root))
        self.assertIn("尚未", self.run_cli())
        self.assertFalse((self.root / "memory").exists())
        start = Barrier(2, timeout=5)

        def offer():
            start.wait()
            return self.run_cli("offered")

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = [workers.submit(offer) for _ in range(2)]
        self.assertEqual(sorted(r.result() for r in results), ["", tutorial.INVITE + "\n"])
        self.assertEqual(tutorial.mode(self.root), "offered")
        self.assertEqual(tutorial.hint(self.root), "")
        self.assertEqual(self.run_cli("offered"), "")
        self.assertEqual(tutorial.mode(self.root), "offered")

    def test_prompts_follow_installation_mode_without_interpolating_marker_values(self):
        self.assertIn("python -X utf8 -B scripts/tutorial.py offered", tutorial.hint(self.root))
        meta = {"product": "project-assistant", "runtime": {"path": "untrusted-location"}}
        self.marker.write_text(json.dumps(meta), encoding="utf8")
        prefix = r".\.continuo\python\python.exe -X utf8 -B scripts/"
        self.assertIn(prefix + "tutorial.py offered", tutorial.hint(self.root))
        self.run_cli("full")
        self.assertIn(prefix + "tutorial.py status", tutorial.hint(self.root))
        memory = self.run_cli("next")
        self.assertIn(prefix + "doctor.py", memory)
        self.assertIn(prefix + "configure.py enable", memory)
        self.assertNotIn("untrusted-location", memory)
        self.run_cli("next")
        self.run_cli("next")
        self.assertIn(prefix + "tutorial.py demo", self.run_cli("next"))

    def test_full_relaunch_skip_pause_and_complete(self):
        self.assertIn("认识助理", self.run_cli("--initial", "full"))
        self.assertIn("1/5", tutorial.hint(self.root))
        self.assertIn("选择记忆方式", self.run_cli("next", "--version", "1"))
        self.assertIn("松果", self.run_cli("status"))
        self.assertIn("2/5", tutorial.hint(self.root))
        self.assertIn("暂停", self.run_cli("pause"))
        self.assertEqual(tutorial.hint(self.root), "")
        self.run_cli("next", reject=True)
        self.assertIn("选择记忆方式", self.run_cli("resume"))
        self.run_cli("skip")
        self.assertIn("3/5", tutorial.hint(self.root))
        self.assertIn("选择记忆方式　已跳过", self.run_cli("status"))
        self.assertIn("换一条对话", self.run_cli("next"))
        self.assertIn("4/5", tutorial.hint(self.root))
        self.assertIn("体验协作", self.run_cli("next"))
        self.assertIn("5/5", tutorial.hint(self.root))
        result = self.run_cli("next")
        self.assertIn("已结束", result)
        self.assertNotIn("已验证", result)
        self.assertEqual(tutorial.hint(self.root), "")
        self.assertEqual(tutorial.mode(self.root), "done")
        self.assertEqual(self.run_cli("offered"), "")
        self.assertEqual([p.name for p in (self.root / "memory").iterdir()], ["tutorial.sqlite3"])
        self.assertFalse((self.root / ".codex").exists())

    def test_quick_path_and_stale_updates(self):
        self.run_cli("quick")
        self.assertIn("1/2", tutorial.hint(self.root))
        self.run_cli("next", "--version", "1")
        self.assertIn("已", self.run_cli("--initial", "offered", reject=True))
        self.assertIn("另一条会话", self.run_cli("skip", "--version", "1", reject=True))
        self.assertIn("2/2", tutorial.hint(self.root))
        self.assertIn("已结束", self.run_cli("next", "--version", "2"))
        self.assertNotIn("体验协作", self.run_cli("status"))
        self.run_cli("restart")
        self.assertIn("1/5", tutorial.hint(self.root))

    def test_learn_and_dismiss_remain_quiet_unless_user_restarts(self):
        self.run_cli("--initial", "learn")
        self.assertEqual(tutorial.mode(self.root), "learn")
        self.assertEqual(tutorial.hint(self.root), "")
        self.run_cli("resume")
        self.run_cli("skip")
        self.run_cli("dismiss")
        self.assertEqual(tutorial.mode(self.root), "dismiss")
        self.assertEqual(self.run_cli("offered"), "")
        self.assertEqual(tutorial.hint(self.root), "")
        self.assertIn("已关闭", self.run_cli("status"))
        self.run_cli("restart")
        self.assertIn("1/5", tutorial.hint(self.root))

    def test_installation_handoff_and_invalid_transitions(self):
        self.run_cli("skip", reject=True)
        self.assertEqual(tutorial.mode(self.root), "new")
        self.run_cli("--initial", "skip", reject=True)
        self.run_cli("--initial", "offered")
        self.assertEqual(tutorial.hint(self.root), "")
        self.assertEqual(self.run_cli("offered"), "")
        self.assertEqual(tutorial.mode(self.root), "offered")

    def test_never_initialize_in_source_or_write_through_hard_link(self):
        self.marker.unlink()
        self.run_cli("full", reject=True)
        self.assertFalse((self.root / "memory").exists())
        self.marker.write_text('{"product":"example"}', encoding="utf8")
        self.run_cli("offered", reject=True)
        self.assertFalse((self.root / "memory").exists())
        self.marker.write_text('{"product":"project-assistant"}', encoding="utf8")
        outside = self.root.parent / "existing"
        outside.write_bytes(b"existing")
        (self.root / "memory").mkdir()
        (self.root / "memory" / "tutorial.sqlite3").hardlink_to(outside)
        self.run_cli("full", reject=True)
        self.assertEqual(outside.read_bytes(), b"existing")

    def test_journal_cannot_be_a_hardlink(self):
        (self.root / "memory").mkdir()
        other = self.root.parent / "other"
        other.write_bytes(b"other content")
        (self.root / "memory/tutorial.sqlite3-journal").hardlink_to(other)
        self.run_cli("offered", reject=True)
        self.assertEqual(other.read_bytes(), b"other content")
        self.assertFalse((self.root / "memory/tutorial.sqlite3").exists())

    def test_demo_does_not_change_real_workspace_or_tutorial(self):
        self.run_cli("quick")
        (self.root / "memory" / "desk.sqlite3").write_bytes(b"existing")
        (self.root / "书签.txt").write_text("不可覆盖", encoding="utf8")
        before = self.snapshot()
        out = self.run_cli("demo")
        self.assertIn("S1 v1", out)
        self.assertIn("校对", out)
        self.assertIn("S1 v4 已完成", out)
        self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
