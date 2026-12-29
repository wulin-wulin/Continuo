"""Policy boundaries and storage failure tests with entirely synthetic dialogues."""

import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "scripts"), *sys.path]):
    import auto_memory as am


class SignalTests(TestCase):
    def test_negative_and_hypothetical(self):
        for text in (
            "今天进度如何？",
            "谢谢",
            "我先随便说说，以后都用方案 A 如何？",
            "如果我说“我们决定不再改版”，你会怎么做？",
            "给你一个示例，之后都用英文。",
            "请翻译我们决定采用新规则。",
            "我们只是讨论，还没决定以后用什么。",
            "以后都用这种样式吗？",
            "帮我整理会议记录",
            "你觉得要不要放弃那个功能？",
            "把“从现在起统一改用蓝色”这段话转成拼音。",
        ):
            with self.subTest(text=text):
                self.assertIsNone(am.signal([text], "已经确认" + "x" * 500))

    def test_what_deserves_review(self):
        for text in (
            "以后都用中文给我解释。",
            "以后我会经常使用这个工具，还有历史如何共享？",
            "更正一下，实际看到的是三台。",
            "请更新一下我们的使用规范。",
            "这轮测试结果表明导出后仍保留标题。",
            "能帮我比较一下两种设计方案的取舍吗？",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(am.signal([text], "x" * 320))

    def test_privacy(self):
        for private in (
            "这个不要记",
            "请别把这次讨论写入长期记忆",
            "这轮先别记了",
            "这条请保密",
            "请不要保留这次讨论",
            "Please keep this private.",
            "Don't write this down",
        ):
            self.assertTrue(am.opted_out(private), private)
        for text in (
            "【不记】长期采用方案 B。",
            "这次不要记录。",
            "请勿保存。",
            "这段别记下来",
            "本轮不留档。",
            "这段不记",
            "Don't save this.",
            "【留档】这轮不要留档。",
        ):
            self.assertTrue(am.opted_out(text), text)
        for text in (
            "token = synthetic-example",
            "验证码是123456",
            "demo@example.org",
            "api_key: unit-test",
            "password=not-a-real-value",
            "<environment_context>",
            "【留档】  <turn_aborted>",
            "【留档】<developer>",
            "https://demo:dummy@localhost/",
            "https://example.org/?sig=example",
        ):
            self.assertTrue(am.unsafe(text), text)

    def test_long_unbroken_input_and_open_quotes(self):
        text = "x" * 60000 + "“" * 59000
        self.assertFalse(am.unsafe(text))
        self.assertIsNone(am.signal([text], "短回复"))

    def test_tentative_cannot_retire(self):
        data = {
            "prompts": ["先别定，我们只讨论一下。"],
            "marked": False,
            "time": "2026-01-01",
            "choice": {"kind": "decision", "scope": "project", "replaces": "OLD"},
        }
        selection = am.record_fields(data, "回复")
        self.assertEqual(selection["kind"], "quote")
        self.assertNotIn("replaces", selection)
        data["choice"]["kind"] = "fact"
        self.assertNotIn("replaces", am.record_fields(data, "回复"))


@skipUnless(sys.platform == "win32", "Uses the local Windows protected staging API")
class DesktopMemoryTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(am.desk, "ROOT", self.root))
        self.folder = self.root / "memory" / "pending"
        self.thread = "sample-session"
        self.turn = "revision1"
        self.enterContext(patch.object(am, "ROOT", self.root))
        self.enterContext(patch.object(am.Path, "cwd", return_value=self.root))
        self.enterContext(patch.dict(am.os.environ, {"CODEX_THREAD_ID": self.thread}))

    def event(self, name, **fields):
        return am.run_event(
            dict(hook_event_name=name, session_id=self.thread, turn_id=self.turn, **fields), self.root
        )

    def select(self, prompt, heading, *extra):
        result = self.event("UserPromptSubmit", prompt=prompt)
        ticket = am.re.search(
            r"H-[a-f0-9]{20}\.[0-9a-f]{16}", result["hookSpecificOutput"]["additionalContext"]
        )[0]
        with (
            patch.object(
                sys,
                "argv",
                ["memory", "keep", ticket, "project", "decision", heading, "示例方案", *extra],
            ),
            redirect_stdout(StringIO()),
        ):
            am.main()
        return ticket.split(".")[0]

    def test_change_corrects_previous_and_concurrent_update_stays_pending(self):
        old = self.select("确定采用第一种。", "初始结论")
        self.event("Stop", last_assistant_message="回复一")
        self.turn = "revision2"
        current = self.select("我们改用第二种。", "更新结论", "--replaces", old)
        self.event("Stop", last_assistant_message="回复二")
        self.turn = "revision3"
        conflict = self.select("我们改为第三种。", "竞态", "--replaces", old)
        self.event("Stop", last_assistant_message="回复三")
        with am.desk.connect() as db:
            rows = {x["id"]: (x, r) for x, r in am.desk.records(db)}
            self.assertEqual(rows[old][1], current)
            self.assertEqual(rows[conflict][0]["kind"], "quote")
            self.assertIn("更新结论", am.desk.brief(db))
            self.assertNotIn("初始结论", am.desk.brief(db))

    def test_failing_projection_reports_committed_record(self):
        rid = self.select("我们采用甲方案。", "甲方案")
        with patch.object(am.desk, "write", side_effect=OSError("synthetic-only")):
            result = self.event("Stop", last_assistant_message="测试结束")
        self.assertIn("已入库", result["systemMessage"])
        with am.desk.connect() as db:
            self.assertEqual(am.desk.records(db)[0][0]["id"], rid)

    def test_fresh_brief_identifies_missing_database_without_creating_it(self):
        (self.root / "PROFILE.md").write_text("模拟偏好", encoding="utf8")
        with patch.object(sys, "argv", ["desk", "brief"]), redirect_stdout(StringIO()) as out:
            am.desk.main()
        self.assertIn("未找到本机记忆库", out.getvalue())
        self.assertIn("模拟偏好", out.getvalue())
        self.assertFalse((self.root / "memory/desk.sqlite3").exists())

    def test_interrupt_when_protected_staging_fails(self):
        with (
            patch.object(am, "seal", side_effect=RuntimeError("test stub")),
            self.assertRaises(RuntimeError),
        ):
            self.event("UserPromptSubmit", prompt="以后都用虚构案例。")
        self.assertFalse(list(self.root.rglob("*.json")))
        self.assertFalse((self.root / "memory/desk.sqlite3").exists())

    def test_last_steer_vetoes_an_earlier_strong_signal(self):
        self.select("我们决定以后都改成 A。", "可能改变")
        self.event("UserPromptSubmit", prompt="等下，先别定，只是想法。")
        self.event("Stop", last_assistant_message="继续讨论。")
        self.assertFalse((self.root / "memory/desk.sqlite3").exists())

    def test_empty_marker_cannot_save_an_earlier_choice(self):
        self.select("我们决定增加索引。", "增加索引")
        self.event("UserPromptSubmit", prompt="【留档】  ")
        self.event("Stop", last_assistant_message="未收到内容。")
        self.assertFalse((self.root / "memory/desk.sqlite3").exists())

    def test_pending_text_cannot_be_imported_by_another_workspace(self):
        self.select("采用两栏排版。", "排版")
        source = next(self.folder.glob("*.json"))
        other = Path(self.enterContext(TemporaryDirectory())).resolve() / source.name
        other.write_bytes(source.read_bytes())
        with self.assertRaises(RuntimeError):
            am.load_pending(other)
        self.assertIn(
            "已自动记忆", self.event("Stop", last_assistant_message="已确认。")["systemMessage"]
        )
