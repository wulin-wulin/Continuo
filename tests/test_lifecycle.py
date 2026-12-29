"""Exercise the real desk commands with synthetic records, never an installed desk."""

import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    import desk
    import lifecycle


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(desk, "ROOT", self.root))
        self.cli("rebuild")

    def cli(self, *args):
        with patch.object(sys, "argv", ["desk", *args]), redirect_stdout(io.StringIO()) as output:
            desk.main()
        return output.getvalue()

    def note(self, key, kind="fact", *, title=None, summary=None, scope="project", extra=()):
        self.cli(
            "note",
            key,
            "--kind",
            kind,
            "--scope",
            scope,
            "--title",
            title or "纸张报价" + key,
            "--summary",
            summary or "已核对报价" + key,
            "--source",
            "资料" + key,
            *extra,
        )

    def move(self, k, layer):
        return self.cli("layer", k, "--set", layer, "--reason", "本次确认变更层级")

    def batch(self, *keys):
        return self.cli("review", "preview", *keys).split()[1]

    def files(self):
        return {p.name: p.read_bytes() for p in self.root.rglob("*.md")}

    def test_old_core_and_relevant_work_beat_recent_noise(self):
        self.note("S1", "decision", title="必须得到照片许可")
        self.move("S1", "core")
        self.note("S2", "decision", title="折页装订标准")
        desk.store_many(
            [
                {
                    "id": f"N{i}",
                    "time": "2025-01-01T00:00:00Z",
                    "title": "春季安排" + str(i),
                    "kind": "decision",
                    "scope": "project",
                    "summary": f"摘要{i}",
                    "thread": "demo",
                    "turn": f"t{i}",
                    "messages": [{"role": "user", "text": "不可注入的精选原话"}],
                }
                for i in range(30)
            ]
        )
        text = self.cli("brief", "--focus", "折页装订")
        self.assertLess(text.index("必须得到照片许可"), text.index("折页装订标准"))
        self.assertLess(text.index("折页装订标准"), text.index("春季安排"))
        self.assertLessEqual(len(text), 1750)
        self.assertNotIn("不可注入", text)
        self.assertNotIn("不可注入", self.cli("health"))
        self.note("S3", "decision", title="统一使用自摄照片", extra=("--replaces", "S1"))
        self.assertIn("核心 S3", self.cli("brief"))
        self.assertNotIn("必须得到照片许可", self.cli("brief"))

    def test_archive_does_not_reactivate_by_search(self):
        self.note("D1", "decision", title="早期装订")
        self.move("D1", "archive")
        self.assertNotIn("早期装订", self.cli("brief", "--focus", "装订"))
        self.assertNotIn("早期装订", self.cli("find", "装订"))
        self.assertIn("早期装订", self.cli("find", "装订", "--layer", "archive"))
        self.assertIn("早期装订", self.cli("find", "装订", "--history"))
        self.assertIn("复用 0", self.cli("layer", "D1"))
        with self.assertRaises(ValueError):
            self.cli("use", "D1")
        self.cli("use", "D1", "--wake")
        for _ in range(4):
            self.cli("use", "D1")
        self.assertIn("早期装订", self.cli("brief"))
        self.assertIn("提升", self.cli("health"))
        self.cli("verify")

    def test_expiry_automatic_without_deletion_or_false_dismissal(self):
        self.note("F1")
        self.note("D1", "decision", title="长期测试计划")
        for key in ("F1", "D1"):
            if key == "D1":
                with self.assertRaises(ValueError):
                    self.cli("layer", key, "--expires", "2000-01-01", "--reason", "无效")
            else:
                self.cli("layer", key, "--expires", "2000-01-01", "--reason", "到期")
        self.assertNotIn("纸张报价F1", self.cli("brief"))
        self.assertIn("到期", self.cli("health"))
        self.note("F2")
        self.assertIn("纸张报价F1", self.cli("find", "--layer", "pending"))
        self.assertIn("长期测试计划", self.cli("brief"))
        self.assertIn("已核对报价F1", self.cli("show", "F1"))
        self.assertIn("纸张报价F1", self.cli("find", "纸张报价F1", "--history"))
        with self.assertRaises(ValueError):
            self.cli("use", "F1", "--wake")
        with self.assertRaises(ValueError):
            self.move("F1", "active")
        self.cli("layer", "F1", "--set", "active", "--expires", "none", "--reason", "新证据已核实")
        self.assertIn("纸张报价F1", self.cli("brief"))
        self.cli("verify")

    def test_expired_task_reference_warns_without_removing_evidence(self):
        self.note("F1")
        self.cli(
            "task", "P", "--title", "排版", "--state", "next", "--step", "核对", "--evidence", "F1"
        )
        self.cli("layer", "F1", "--expires", "2010-01-01", "--reason", "过期")
        self.cli("sweep")
        for op in [("brief",), ("find", "F1"), ("show", "F1")]:
            self.assertIn("已到期，先复核", self.cli(*op))
        self.assertIn("活跃", self.cli("layer", "F1"))
        self.cli("verify")

    def test_quiet_scan_only_when_due(self):
        self.note("F1")
        self.cli("layer", "F1", "--expires", "2000-01-01", "--reason", "到期")
        with desk.connect(True) as db:
            db.execute("UPDATE memory_policy SET checked=0")
        flag = self.root / "memory/auto.paused"
        flag.touch()
        desk.maintain_if_due()
        self.assertIn("活跃", self.cli("layer", "F1"))
        flag.unlink()
        desk.maintain_if_due()
        self.assertIn("待清理", self.cli("layer", "F1"))
        with patch.object(lifecycle, "sweep", side_effect=AssertionError("repeat scan")):
            desk.maintain_if_due()
        self.cli("verify")

    def test_prompt_not_repeated_after_defer(self):
        self.note("F1")
        self.move("F1", "pending")
        self.assertNotIn("待核实清理项", self.cli("brief"))
        self.cli("reminders", "--threshold", "1")
        self.assertIn("待核实清理项", self.cli("brief"))
        token = self.batch("F1")
        self.cli("review", "cancel", token)
        self.assertNotIn("待核实清理项", self.cli("brief"))
        with self.assertRaises(ValueError):
            self.cli("review", "delete", token, "--confirm", "F1")
        self.cli("reminders", "--days", "0")
        self.assertIn("待核实清理项", self.cli("brief"))
        self.cli("reminders", "--threshold", "0")
        self.assertNotIn("待核实清理项", self.cli("brief"))
        self.assertIn("纸张报价F1", self.cli("show", "F1"))

    def test_approval_binds_entire_batch_and_mirrors(self):
        for k in ("D1", "D2"):
            self.note(k)
        batch = self.batch("D1", "D2")
        self.cli("use", "D2")
        with self.assertRaises(ValueError):
            self.cli("review", "delete", batch, "--confirm", "D1")
        batch = self.batch("D1", "D2")
        self.cli("review", "delete", batch, "--confirm", "D1")
        self.assertFalse((self.root / "memory/records/D1.md").exists())
        self.assertNotIn("纸张报价D1", (self.root / "memory/INDEX.md").read_text(encoding="utf8"))
        self.assertIn("纸张报价D2", self.cli("show", "D2"))
        with self.assertRaises(ValueError):
            self.cli("review", "delete", batch, "--confirm", "D2")
        with self.assertRaises(ValueError):
            self.note("D1")
        self.cli("verify")

    def test_two_processes_cannot_redeem_the_same_preview(self):
        self.note("A1")
        self.note("A2")
        token = self.batch("A1", "A2")
        scripts = self.root / "scripts"
        scripts.mkdir()
        for name in ("desk", "review", "taskboard", "lifecycle", "selection"):
            shutil.copyfile(SCRIPTS / (name + ".py"), scripts / (name + ".py"))
        children = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-B",
                    "scripts/desk.py",
                    "review",
                    "delete",
                    token,
                    "--confirm",
                    k,
                ],
                cwd=self.root,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            for k in ("A1", "A2")
        ]
        results = [child.communicate(timeout=20) for child in children]
        self.assertEqual(sum(c.returncode == 0 for c in children), 1, results)
        self.assertIn("已使用", b"".join(out + err for out, err in results).decode("utf8"))
        self.assertEqual(len(list((self.root / "memory/records").glob("*.md"))), 1)
        self.cli("verify")

    def test_new_task_evidence_blocks_previous_consent(self):
        self.note("D1")
        batch = self.batch("D1")
        self.cli(
            "task",
            "A",
            "--title",
            "准备手册",
            "--state",
            "next",
            "--step",
            "写作",
            "--evidence",
            "参考d1的报价",
        )
        with self.assertRaises(ValueError):
            self.cli("review", "delete", batch, "--confirm", "D1")
        with self.assertRaises(ValueError):
            self.move("D1", "pending")
        self.assertIn("纸张报价D1", self.cli("brief"))
        self.cli("verify")

    def test_cleanup_rolls_back_when_projection_removal_fails(self):
        self.note("A")
        self.note("B")
        batch = self.batch("A", "B")
        before = self.files()
        original = Path.unlink

        def fail(path, *args, **kwargs):
            if path.name == "B.md":
                raise PermissionError("synthetic locked projection")
            return original(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail), self.assertRaises(PermissionError):
            self.cli("review", "delete", batch, "--confirm", "A", "B")
        self.assertEqual(self.files(), before)
        self.cli("verify")
        for k in ("A", "B"):
            self.assertIn("纸张报价" + k, self.cli("show", k))

    def merge(self, anchor="D2"):
        return self.cli(
            "consolidate",
            "C1",
            "D1",
            "D2",
            "--current",
            anchor,
            "--title",
            "印刷结论",
            "--summary",
            "首版采用黑白，彩色仍是候选",
            "--source",
            "选稿会核实",
        )

    def test_consolidation_keeps_sources_inactive_and_provenance_intact(self):
        self.note("D1", "option", title="封面用彩色")
        self.note("D2", "decision", title="暂时用黑白")
        before = (self.root / "memory/records/D2.md").read_bytes()
        with self.assertRaises(ValueError):
            self.merge("D1")
        self.merge()
        self.assertEqual((self.root / "memory/records/D2.md").read_bytes(), before)
        self.assertIn("D1、D2", self.cli("show", "C1"))
        self.assertIn("印刷结论", self.cli("brief"))
        self.assertNotIn("暂时用黑白", self.cli("brief"))
        self.assertIn("封面用彩色", self.cli("find", "--layer", "archive"))
        with self.assertRaises(ValueError):
            self.batch("D1")
        self.note("D3", "decision", title="改用彩色", extra=("--replaces", "D2"))
        self.assertNotIn("印刷结论", self.cli("brief"))
        self.assertIn("印刷结论", self.cli("find", "--layer", "archive"))
        self.cli("verify")

        with self.assertRaises(ValueError):
            self.cli("use", "C1", "--wake")
        with self.assertRaises(ValueError):
            self.move("C1", "active")

    def test_expiry_survives_manual_archive_and_keep(self):
        self.note("F1")
        self.cli("layer", "F1", "--expires", "2000-01-01", "--reason", "到期")
        self.move("F1", "archive")
        self.assertIn("2000-01-01", self.cli("layer", "F1"))
        with self.assertRaises(ValueError):
            self.cli("use", "F1", "--wake")
        self.cli("review", "keep", self.batch("F1"))
        self.assertIn("2000-01-01", self.cli("layer", "F1"))
        self.assertNotIn("纸张报价F1", self.cli("brief"))
        self.cli("verify")

    def test_expiry_survives_wake_and_use(self):
        self.note("F1")
        self.cli("layer", "F1", "--expires", "2099-01-01", "--reason", "长期报价")
        self.move("F1", "archive")
        self.cli("use", "F1", "--wake")
        self.assertIn("2099-01-01", self.cli("layer", "F1"))

    def test_cannot_archive_task_evidence_by_consolidation(self):
        self.note("D1")
        self.note("D2")
        self.cli(
            "task", "T1", "--title", "打印", "--state", "next", "--step", "校对", "--evidence", "D1"
        )
        with self.assertRaises(ValueError):
            self.merge()
        self.assertIn("活跃", self.cli("layer", "D1"))
        self.cli("layer", "D2", "--expires", "2099-01-01", "--reason", "明确有效期")
        self.cli(
            "task",
            "T1",
            "--state",
            "done",
            "--version",
            "1",
            "--step",
            "核对完毕",
            "--evidence",
            "结束",
        )
        with self.assertRaises(ValueError):
            self.merge()
        self.cli("verify")

    def test_erase_source_invalidates_unversioned_synthesis(self):
        self.note("D1")
        self.note("D2")
        self.merge()
        with desk.connect(True) as db:
            db.execute("DELETE FROM memory_state WHERE id='C1'")
        batch = self.batch("D1", "--erase")
        self.cli("review", "delete", batch, "--confirm", "D1", "--erase")
        self.assertIn("归档", self.cli("layer", "C1"))
        with self.assertRaises(ValueError):
            self.cli("use", "C1", "--wake")
        self.cli("verify")

    def test_reference_in_new_short_fields_revokes_batch(self):
        self.note("Z1")
        token = self.batch("Z1")
        self.note("K1", "decision", summary="见 z1 条目")
        with self.assertRaises(ValueError):
            self.cli("review", "delete", token, "--confirm", "Z1")
        self.assertIn("依据 K1", self.cli("layer", "Z1"))
        self.assertTrue(desk.sensitive("确认批次" + token))
        self.cli("verify")

    def test_consolidation_rejects_incompatible_records(self):
        self.note("D1", "option", scope="personal")
        self.note("D2", "decision")
        with self.assertRaises(ValueError):
            self.merge()
        self.assertNotIn("印刷结论", self.cli("brief"))
        self.assertIn("纸张报价D2", self.cli("brief"))

    def test_archived_projections_are_verified_and_rebuilt(self):
        self.note("F1")
        self.move("F1", "archive")
        self.cli("verify")
        path = self.root / "memory/INDEX.md"
        path.write_text("bad", encoding="utf8")
        self.cli("rebuild")
        self.assertIn("归档", path.read_text(encoding="utf8"))
        self.cli("verify")

    def test_legacy_read_only_database(self):
        self.note("D1", "decision")
        with desk.connect(True) as db:
            for name in ("memory_state", "memory_reviews", "memory_policy"):
                db.execute("DROP TABLE " + name)
        self.cli("verify")
        self.assertIn("纸张报价D1", self.cli("brief"))
        self.assertIn("活跃 1", self.cli("health"))
        self.assertIn("活跃", self.cli("layer", "D1"))
        self.assertIn("5 条", self.cli("reminders"))
        with desk.connect() as db:
            self.assertFalse(lifecycle.exists(db, "memory_state"))
        self.move("D1", "core")
        self.assertIn("核心 D1", self.cli("brief"))


if __name__ == "__main__":
    unittest.main()
