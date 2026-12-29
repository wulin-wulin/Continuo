"""Local-only tests. Every write targets a fresh, isolated directory."""

import importlib.util
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
spec = importlib.util.spec_from_file_location(
    "localdesk", Path(__file__).resolve().parents[1] / "scripts/desk.py"
)
desk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(desk)


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(desk, "ROOT", self.root))
        self.cli("rebuild")

    def cli(self, *args):
        stream = io.StringIO()
        with patch.object(sys, "argv", ["desk.py", *args]), redirect_stdout(stream):
            desk.main()
        return stream.getvalue()

    def sample(self, key="D1", **fields):
        item = {
            "id": key,
            "scope": "project",
            "kind": "option",
            "title": "早期想法",
            "summary": "这只是摘要里的一个词。",
            "time": "2026-01-01T00:00:00Z",
            "thread": "fake-session",
            "turn": "fake-turn",
            "messages": [
                {"role": "user", "id": "m-1", "text": "  先看 8 张 插图\n~~~~~\n  \n"},
                {"role": "assistant", "text": "回复示例\r\n"},
            ],
        }
        item.update(fields)
        return item

    def read(self):
        with desk.connect() as conn:
            return desk.records(conn)

    def test_exact_and_idempotent(self):
        item = self.sample()
        desk.store_many([item, item])
        self.assertEqual(self.read(), [(item, None)])
        self.cli("verify")
        with self.assertRaises(ValueError):
            desk.save_record(self.sample(title="覆盖"))
        self.assertIn("先看 8 张", self.cli("show", "D1", "--role", "user"))
        self.assertNotIn("回复示例", self.cli("show", "D1", "--role", "user"))
        self.assertNotIn("回复示例", self.cli("brief"))
        self.assertIn("用户原话", self.cli("find", "先看8张"))
        self.assertIn("所选原文中没有", self.cli("show", "D1", "--around", "摘要"))
        self.assertIn("先看 8 张", self.cli("show", "D1", "--around", "8张插图"))
        self.assertIn("没有命中", self.cli("find", "8张照片"))

    def test_corrections_are_traceable_and_not_reactivated(self):
        desk.store_many(
            [
                self.sample(kind="decision"),
                self.sample(
                    "D2",
                    kind="decision",
                    title="修正后的方向",
                    replaces="D1",
                    messages=[{"role": "user", "text": "更正措辞"}],
                ),
            ]
        )
        self.assertNotIn("早期想法", self.cli("brief"))
        self.assertIn("修正后的方向", self.cli("brief"))
        self.assertIn("修正后的方向", self.cli("find", "8张插图"))
        self.assertIn("已被 D2 取代", self.cli("find", "早期", "--history"))
        with self.assertRaises(ValueError):
            desk.save_record(self.sample("D3", replaces="D1"))
        with self.assertRaises(ValueError):
            self.cli("forget", "D2", "--confirm", "D1")
        with self.assertRaises(ValueError):
            self.cli("forget", "D2", "--confirm", "D2")
        token = self.cli("review", "preview", "D2", "--erase").split()[1]
        self.cli("review", "delete", token, "--confirm", "D2", "--erase")
        self.assertNotIn("早期想法", self.cli("brief"))
        self.assertNotIn("修正后的方向", self.cli("find", "--history"))
        self.assertIn("已移除", self.cli("find", "8张插图"))
        self.assertFalse((self.root / "memory/records/D2.md").exists())
        with self.assertRaises(ValueError):
            desk.save_record(self.sample("D2"))
        self.cli("verify")

    def test_atomic_and_scoped(self):
        for fields in [{"scope": "personal"}, {"time": "2025-01-02T10:10:00Z"}]:
            with self.assertRaises(ValueError):
                desk.store_many([self.sample(), self.sample("D2", replaces="D1", **fields)])
            self.assertEqual(self.read(), [])
        with self.assertRaises(ValueError):
            desk.save_record(self.sample(related=["unknown"]))
        self.cli("verify")

    def test_classification_preserves_messages_and_source(self):
        first = self.sample()
        marked = self.sample("H-abc", kind="quote", scope="inbox")
        desk.store_many([first, marked])
        args = (
            "classify",
            "H-abc",
            "--scope",
            "project",
            "--kind",
            "decision",
            "--title",
            "明确采纳",
            "--summary",
            "已核对",
            "--replaces",
            "D1",
        )
        self.cli(*args)
        saved = self.read()[0][0]
        for k in ("id", "thread", "time", "turn", "messages"):
            self.assertEqual(saved[k], marked[k])
        self.assertIn("明确采纳", self.cli("brief"))
        with self.assertRaises(ValueError):
            self.cli(*args)
        self.cli("verify")

    def test_unsafe_data_and_internal_messages(self):
        for msg in [
            {"role": "tool", "text": "X"},
            {"role": "user", "text": "<environment_context>"},
            {"role": "user", "text": "password=unit-test-abc"},
            {"role": "assistant", "text": "  <send_user_message_question_reply>"},
        ]:
            with self.assertRaises(ValueError):
                desk.save_record(self.sample(messages=[msg]))
        for key in ["../bad", "NUL", "com9", "/test", "unsafe.path", "a\n"]:
            with self.assertRaises(ValueError):
                desk.save_record(self.sample(key))
        self.assertEqual(self.read(), [])

    def test_integrity_and_rebuild(self):
        desk.save_record(self.sample())
        for rel in ["NOW.md", "memory/INDEX.md", "memory/records/D1.md"]:
            (self.root / rel).write_text("broken", encoding="utf8")
            with self.assertRaises(ValueError):
                self.cli("verify")
            self.cli("rebuild")
            self.cli("verify")
        with desk.connect(True) as conn:
            conn.execute("UPDATE records SET sha='bad'")
        with self.assertRaises(ValueError):
            self.cli("verify")

    def test_summary_with_source_and_correction(self):
        def note(key, summary, *extra):
            return self.cli(
                "note",
                key,
                "--kind",
                "decision",
                "--title",
                "装帧方案",
                "--source",
                "手册第七章",
                "--summary",
                summary,
                *extra,
            )

        note("N1", "第一版只用黑白")
        self.assertIn("仅摘要", self.cli("show", "N1", "--role", "user"))
        self.assertIn("N1", self.cli("find", "第七章", "--kind", "decision"))
        self.assertNotIn("N1", self.cli("find", "第七章", "--kind", "fact"))
        with self.assertRaises(ValueError):
            note("N2", "第一版只用黑白")
        with self.assertRaises(ValueError):
            self.cli(
                "note",
                "X",
                "--kind",
                "option",
                "--source",
                "讨论会",
                "--title",
                "印刷",
                "--summary",
                "可能改版",
                "--replaces",
                "N1",
            )
        note("N2", "增加彩页", "--replaces", "N1")
        self.assertIn("增加彩页", self.cli("find", "黑白"))
        self.assertIn("N1", self.cli("find", "黑白", "--history"))
        self.assertNotIn("N1", self.cli("brief"))
        self.assertIn("N2", self.cli("brief"))
        self.cli("verify")

    def test_brief_never_cuts_a_task_or_instruction_in_half(self):
        (self.root / "PROJECT.md").write_text(
            "# 我的项目\n" + "文" * 320 + "\n## 接手\n" + "说明" * 50, encoding="utf8"
        )
        (self.root / "PROFILE.md").write_text("仅讨论" * 180, encoding="utf8")
        step = "核对" * 130 + "，不要对外发通知。"
        for i in range(6):
            self.cli(
                "task",
                f"T{i}",
                "--state",
                "next",
                "--title",
                "核查",
                "--step",
                step,
                "--evidence",
                "草稿",
            )
        text = self.cli("brief")
        self.assertIn(step, text)
        self.assertEqual(text.count(step), text.count("待推进"))
        self.assertIn("另有", text)
        self.assertIn("核对 PROJECT.md", text)
        self.assertNotIn("## 接手", text)
        self.assertLessEqual(len(text), 1750)
        self.assertEqual(self.cli("tasks").count(step), 6)

    def test_incremental_archive_and_targeted_lookup(self):
        desk.save_record(self.sample("A"))
        with patch.object(desk, "readable", wraps=desk.readable) as projection:
            desk.save_record(self.sample("B"))
            self.assertEqual([call.args[0]["id"] for call in projection.call_args_list], ["B"])
            projection.reset_mock()
            desk.save_record(self.sample("C", kind="decision", replaces="A"))
            self.assertEqual({call.args[0]["id"] for call in projection.call_args_list}, {"A", "C"})
        with patch.object(desk, "digest", wraps=desk.digest) as checked:
            self.assertIn("已被 C 取代", self.cli("show", "a"))
            self.assertEqual(checked.call_count, 1)
        self.cli("verify")

    def test_task_hand_off(self):
        self.cli(
            "task",
            "E01",
            "--state",
            "next",
            "--title",
            "等待验收",
            "--step",
            "断线先查结果",
            "--evidence",
            "临时日志",
        )
        self.cli("claim", "E01", "--owner", "editor", "--version", "1")
        self.assertIn("需复核", self.cli("brief"))
        self.assertIn("断线先查", self.cli("tasks"))
        self.cli(
            "task",
            "E01",
            "--version",
            "2",
            "--owner",
            "editor",
            "--state",
            "done",
            "--step",
            "已验收",
            "--evidence",
            "正确输出",
        )
        self.assertNotIn("等待验收", self.cli("brief"))
        self.assertIn("已完成", self.cli("tasks", "--all"))
        self.cli("verify")


if __name__ == "__main__":
    unittest.main()
