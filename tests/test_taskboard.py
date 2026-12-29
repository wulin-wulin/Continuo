"""End-to-end task tests. All processes use a temporary local workspace."""

import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier


class TaskBoardTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        shutil.copytree(Path(__file__).resolve().parents[1] / "scripts", self.root / "scripts")
        self.db = self.root / "memory" / "desk.sqlite3"

    def process(self, *args):
        return subprocess.run(
            [sys.executable, "-E", "-S", "-X", "utf8", "-B", "scripts/desk.py", *args],
            cwd=self.root,
            check=False,
            capture_output=True,
            timeout=20,
            encoding="utf-8",
        )

    def cli(self, *args, reject=False):
        result = self.process(*args)
        if reject:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def create(self):
        self.assertIn(
            "T1 v1",
            self.cli(
                "task",
                "T1",
                "--state",
                "next",
                "--title",
                "撰写序言",
                "--step",
                "写第一稿",
                "--evidence",
                "目录.md",
            ),
        )

    def test_only_one_process_can_claim_same_version(self):
        self.create()
        start = Barrier(2, timeout=10)

        def claim(who):
            start.wait()
            return self.process("claim", "T1", "--owner", who, "--version", "1")

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(claim, ["作者甲", "作者乙"]))
        self.assertEqual(sum(r.returncode == 0 for r in results), 1, results)
        self.assertIn("版本冲突", next(r.stderr for r in results if r.returncode))
        history = self.cli("timeline", "T1")
        self.assertEqual(history.count("认领"), 1)
        self.assertIn("T1 v2", history)
        self.cli("verify")

    def test_interruption_handoff_stale_write_and_completion(self):
        self.create()
        self.cli("claim", "T1", "--version", "1", "--owner", "author-1")
        for snapshot in (self.cli("brief"), (self.root / "NOW.md").read_text(encoding="utf-8")):
            self.assertIn("author-1", snapshot)
            self.assertIn("v2", snapshot)
        handoff = (
            "handoff",
            "T1",
            "--version",
            "2",
            "--owner",
            "author-1",
            "--step",
            "续写",
            "--evidence",
            "已核对编辑进程退出，保留 draft.md",
            "--recover",
        )
        self.cli(*handoff, reject=True)
        self.cli(*handoff, "--to", "author-1", reject=True)
        self.cli(*handoff, "--to", "作者乙")
        done = ("task", "T1", "--state", "done", "--step", "归档", "--evidence", "已校对 final.md")
        self.assertIn("版本冲突", self.cli(*done, "--owner", "author-1", "--version", "2", reject=True))
        self.assertIn("负责人", self.cli(*done, "--owner", "author-1", "--version", "3", reject=True))
        self.cli(*done, "--version", "3", reject=True)
        self.cli(
            "handoff",
            "T1",
            "--version",
            "3",
            "--owner",
            "作者乙",
            "--to",
            "reviewer",
            "--step",
            "核对措辞",
            "--evidence",
            "第二稿完成",
        )
        self.cli(*done, "--owner", "reviewer", "--version", "4")
        self.assertNotIn("T1", self.cli("tasks"))
        self.assertNotIn("撰写序言", self.cli("brief"))
        self.assertIn("T1 v5 已完成", self.cli("tasks", "--all"))
        history = self.cli("timeline", "T1")
        for marker in (
            "撰写序言",
            "中断接管",
            "draft.md",
            "转交",
            "第二稿完成",
            "reviewer",
            "final.md",
        ):
            self.assertIn(marker, history)
        self.cli("verify")

    def test_no_overwrite_and_no_empty_evidence(self):
        self.create()
        change = ("task", "t1", "--step", "请确认", "--evidence", "一稿")
        self.cli(*change, "--title", "重复创建", "--state", "next", reject=True)
        self.cli(*change, "--version", "1", "--state", "running", reject=True)
        self.cli("claim", "T1", "--version", "1", "--owner", "bad name", reject=True)
        self.cli("claim", "T1", "--version", "1", "--owner", "writer")
        self.cli("claim", "T1", "--version", "2", "--owner", "other", reject=True)
        for invalid in (" ", "password=example"):
            self.cli(
                "task",
                "T1",
                "--version",
                "2",
                "--owner",
                "writer",
                "--state",
                "done",
                "--evidence",
                invalid,
                "--step",
                "归档",
                reject=True,
            )
        self.cli(
            "handoff",
            "T1",
            "--owner",
            "writer",
            "--version",
            "2",
            "--step",
            "验收",
            "--evidence",
            "一稿完成",
        )
        self.cli(*change, "--version", "3", "--state", "waiting")
        self.cli("claim", "T1", "--version", "4", "--owner", "other", reject=True)
        self.cli(*change, "--version", "4", "--state", "next")
        self.assertIn("T1 v5 待推进", self.cli("tasks"))
        self.cli("verify")

    def test_migration_and_detecting_history_gaps(self):
        self.db.parent.mkdir()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute(
                "CREATE TABLE tasks(id TEXT PRIMARY KEY COLLATE NOCASE, state, title, step, evidence, stamp)"
            )
            db.execute("INSERT INTO tasks VALUES('T1','running','撰写序言','续写','一稿','2026-01-01')")
            db.commit()
        self.cli("rebuild")
        self.cli("rebuild")
        self.assertIn("legacy", self.cli("timeline", "T1"))
        self.cli(
            "handoff",
            "T1",
            "--owner",
            "legacy",
            "--version",
            "1",
            "--recover",
            "--to",
            "writer",
            "--step",
            "续写",
            "--evidence",
            "原会话已结束，保留一稿",
        )
        self.cli("verify")
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("DELETE FROM task_history WHERE version=1")
            db.commit()
        self.assertIn("任务历史", self.cli("verify", reject=True))


if __name__ == "__main__":
    unittest.main()
